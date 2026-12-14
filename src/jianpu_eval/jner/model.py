"""The written view W of a jianpu excerpt (spec §3.1) and its JSON form.

An anchor is one visible digit (1-7) or rest digit (0), in reading order. Its written parts are fields of the
anchor, so a dash belongs to the anchor it lengthens and is not an anchor itself:

  digit             1-7, or 0 for a rest
  octave_up/down    dots above / below, counted separately
  accidental        the sign printed on this digit: none, sharp, flat, natural, double-sharp, double-flat.
                    A sign that is not printed (its effect carried from earlier in the bar) is "none"
  underline         underline levels under this digit (a line across several digits counts once per digit)
  aug_dots          augmentation dots
  dashes            extension dashes owned by this digit
  rel, dur          derived content: semitones above the tonic's reference octave, and crotchets (exact
                    fractions). Never counted as written units

Field states (spec §4). In a W file a field's value is either known (a value, including an explicit "none" or
0) or null. What a null means comes from the side's `capabilities`:
  capabilities[category] == "unsupported"   the system never outputs this category (every value is null)
  otherwise                                 null = unknown for this instance (output incomplete or unreadable)
An adapter that loses information it could have read is a bug (status adapter_error), not a field state.

Boundaries are interior bar lines between two adjacent anchors: (left, right, type) with type "|", "||",
"|.", ".|:", ":|." ... A bar line before the first or after the last anchor is kept apart (start/end) and
is not in the main scores (spec §7). Marks are (type, target anchor); v0.1 scores trill, fermata, staccato,
and keeps any other type the source has (accent, dynamics ...) for information.
"""

import json
from dataclasses import asdict, dataclass, field
from fractions import Fraction

SCHEMA = "jner-w/0.1"
ACCIDENTALS = ("none", "sharp", "flat", "natural", "double-sharp", "double-flat")
ANCHOR_FIELDS = ("digit", "octave_up", "octave_down", "accidental", "underline", "aug_dots", "dashes")
# token categories of the full v0.1 scope, and the field each comes from
CATEGORIES = ("digit", "octave_up", "octave_down", "accidental", "underline", "aug_dot", "dash", "barline",
              "mark:trill", "mark:fermata", "mark:staccato")
GROUPS = {"digit": "digit", "octave_up": "octave", "octave_down": "octave", "accidental": "accidental",
          "underline": "rhythm", "aug_dot": "rhythm", "dash": "rhythm", "barline": "boundary",
          "mark:trill": "mark", "mark:fermata": "mark", "mark:staccato": "mark"}
FIELD_OF = {"digit": "digit", "octave_up": "octave_up", "octave_down": "octave_down", "accidental": "accidental",
            "underline": "underline", "aug_dot": "aug_dots", "dash": "dashes"}


@dataclass
class Anchor:
    id: str
    kind: str                         # "note" or "rest"
    digit: int | None = None
    octave_up: int | None = 0
    octave_down: int | None = 0
    accidental: str | None = "none"
    underline: int | None = 0
    aug_dots: int | None = 0
    dashes: int | None = 0
    rel: int | None = None            # notes only
    dur: Fraction | None = None
    bbox: list | None = None          # [x0, y0, x1, y1] in page pixels, when known
    src: str = ""                     # source token, for reports
    note: str = ""                    # free text (review comments, adapter remarks)


@dataclass
class Boundary:
    left: str
    right: str
    type: str | None = "|"            # None = position known, type unknown


@dataclass
class Mark:
    id: str
    type: str                         # trill, fermata, staccato, or another name kept for information
    target: str | None                # anchor id; None = mark seen but target unknown
    src: str = ""
    note: str = ""


@dataclass
class WScore:
    score_id: str
    side: str                         # "reference" or "prediction"
    anchors: list = field(default_factory=list)
    boundaries: list = field(default_factory=list)
    marks: list = field(default_factory=list)
    start_barline: str | None = None
    end_barline: str | None = None
    tonic: str | None = None          # the 1=X header, as read
    meter: str | None = None
    capabilities: dict = field(default_factory=dict)   # category -> "known" | "unsupported"
    status: dict = field(default_factory=dict)         # run_status, parse_status, ...
    provenance: dict = field(default_factory=dict)
    review: dict = field(default_factory=dict)         # human check state of a reference (gt_review tool)

    def index(self):
        return {a.id: k for k, a in enumerate(self.anchors)}

    def capability(self, category):
        return self.capabilities.get(category, "known")

    def to_dict(self):
        d = asdict(self)
        d = {"schema": SCHEMA, **d}
        for a in d["anchors"]:
            if a["dur"] is not None:
                a["dur"] = str(a["dur"])
        return d

    def to_json(self):
        return json.dumps(self.to_dict(), ensure_ascii=False, indent=1)

    @classmethod
    def from_dict(cls, d):
        if d.get("schema") != SCHEMA:
            raise ValueError(f"not a {SCHEMA} file: {d.get('schema')}")
        anchors = [Anchor(**{**a, "dur": Fraction(a["dur"]) if a.get("dur") is not None else None})
                   for a in d.get("anchors", [])]
        return cls(score_id=d["score_id"], side=d["side"], anchors=anchors,
                   boundaries=[Boundary(**b) for b in d.get("boundaries", [])],
                   marks=[Mark(**m) for m in d.get("marks", [])],
                   start_barline=d.get("start_barline"), end_barline=d.get("end_barline"),
                   tonic=d.get("tonic"), meter=d.get("meter"), capabilities=d.get("capabilities", {}),
                   status=d.get("status", {}), provenance=d.get("provenance", {}), review=d.get("review", {}))

    @classmethod
    def load(cls, path):
        return cls.from_dict(json.load(open(path, encoding="utf-8")))

    def save(self, path):
        with open(path, "w", encoding="utf-8") as f:
            f.write(self.to_json())


def validate(w):
    """Structural problems of a W score (empty list = valid). Never repairs anything."""
    errs = []
    ids = [a.id for a in w.anchors]
    if len(set(ids)) != len(ids):
        errs.append("duplicate anchor ids")
    idx = w.index()
    for a in w.anchors:
        if a.kind not in ("note", "rest"):
            errs.append(f"{a.id}: kind {a.kind!r}")
        if a.digit is not None and not (0 <= a.digit <= 7):
            errs.append(f"{a.id}: digit {a.digit}")
        if a.digit is not None and (a.digit == 0) != (a.kind == "rest"):
            errs.append(f"{a.id}: digit {a.digit} with kind {a.kind}")
        if a.accidental is not None and a.accidental not in ACCIDENTALS:
            errs.append(f"{a.id}: accidental {a.accidental!r}")
        for f in ("octave_up", "octave_down", "underline", "aug_dots", "dashes"):
            v = getattr(a, f)
            if v is not None and (not isinstance(v, int) or v < 0):
                errs.append(f"{a.id}: {f}={v!r}")
    for b in w.boundaries:
        if b.left not in idx or b.right not in idx:
            errs.append(f"boundary {b.left}|{b.right}: unknown anchor")
        elif idx[b.right] != idx[b.left] + 1:
            errs.append(f"boundary {b.left}|{b.right}: anchors not adjacent")
    gaps = [(b.left, b.right) for b in w.boundaries]
    if len(set(gaps)) != len(gaps):
        errs.append("two boundaries in one gap")
    for m in w.marks:
        if m.target is not None and m.target not in idx:
            errs.append(f"mark {m.id}: unknown target {m.target}")
    for c, v in w.capabilities.items():
        if c not in CATEGORIES and c != "barline_type":
            errs.append(f"capability for unknown category {c}")
        if v not in ("known", "unsupported"):
            errs.append(f"capability {c}={v!r}")
    return errs


def events_of(w):
    """Content view E of a W score: jianpu_eval.events.Event list (kind, rel, dur), one per anchor."""
    from ..events import Event, with_onsets
    evs = []
    for a in w.anchors:
        evs.append(Event(a.kind, Fraction(0), a.dur if a.dur is not None else Fraction(-1),
                         rel=a.rel if a.kind == "note" else None, src=a.src or a.id))
    return with_onsets(evs)
