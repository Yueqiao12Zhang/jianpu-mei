"""Core music events shared by labels and OMR outputs.

An event is a note or a rest in reading order. Times are exact fractions of a crotchet (quarter note), so a
jianpu digit with no underline, dash or dot lasts 1. Pitch is kept two ways:

  rel   semitones above the tonic's reference octave: 12*octave_dots + major-scale step + alteration.
        It is what the digit, its octave dots and its accidental say, independent of the key, so a misread
        `1=` header does not turn every note into a pitch error. This is the pitch the scorer compares.
  midi  absolute pitch, when the side states a key and an octave convention. Diagnostic only.

Ties are kept as a flag on the first note; tied notes stay separate events (see docs: rules.md).
"""

import json
from dataclasses import asdict, dataclass, field
from fractions import Fraction

MAJOR = [0, 2, 4, 5, 7, 9, 11]
STEP_PC = {"C": 0, "D": 2, "E": 4, "F": 5, "G": 7, "A": 9, "B": 11}


def rel_pitch(degree, alter, octave):
    return 12 * octave + MAJOR[degree - 1] + alter


def tonic_pc(tonic):
    """Pitch class of a tonic name such as 'D', 'Bb', 'F#'."""
    pc = STEP_PC[tonic[0].upper()]
    for c in tonic[1:]:
        pc += {"#": 1, "b": -1, "-": -1}.get(c, 0)
    return pc % 12


@dataclass
class Event:
    kind: str                       # "note" or "rest"
    onset: Fraction                 # crotchets from the first event
    dur: Fraction                   # crotchets
    rel: int | None = None          # notes only, see module docstring
    midi: int | None = None         # notes only, when known
    tie: bool = False               # tied to the next note
    src: str = ""                   # source token or element, for error reports

    def pitch_str(self):
        if self.kind == "rest":
            return "0"
        octave, step = divmod(self.rel, 12)
        names = {0: "1", 1: "#1", 2: "2", 3: "#2", 4: "3", 5: "4", 6: "#4", 7: "5", 8: "#5", 9: "6", 10: "#6",
                 11: "7"}
        return names[step] + ("'" * octave if octave > 0 else "," * -octave)


@dataclass
class Score:
    events: list
    tonic: str | None = None        # the `1=` key the side states, if any
    meters: list = field(default_factory=list)
    info: dict = field(default_factory=dict)

    def notes(self):
        return [e for e in self.events if e.kind == "note"]

    def to_json(self):
        def enc(o):
            if isinstance(o, Fraction):
                return str(o)
            raise TypeError(o)
        d = {"tonic": self.tonic, "meters": self.meters, "info": self.info,
             "events": [asdict(e) for e in self.events]}
        return json.dumps(d, default=enc, ensure_ascii=False, indent=1)

    @classmethod
    def from_json(cls, text):
        d = json.loads(text)
        events = [Event(**{**e, "onset": Fraction(e["onset"]), "dur": Fraction(e["dur"])}) for e in d["events"]]
        return cls(events, d.get("tonic"), d.get("meters", []), d.get("info", {}))


def with_onsets(events):
    """Recompute onsets as the running sum of durations (reading order, no gaps)."""
    t = Fraction(0)
    for e in events:
        e.onset = t
        t += e.dur
    return events
