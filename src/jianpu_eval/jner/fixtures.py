"""A compact text form of W scores for hand-checkable fixtures and controlled perturbations.

One word per anchor, then bar lines and marks:
  [#|b|n] digit  then  ' (upper dot) or , (lower dot) ...  then  _ (underline level) ...  then  . (aug dot) ...
  then - (dash) ...  then optional {trill} {fermata} {staccato}
  a bar line is a separate word: | || |.   (between two anchors: interior; at either end: start/end)
Unknown or unsupported fields are set on the returned anchors by the caller.
rel uses the printed sign only (no carry through the bar); dur = 2^-underlines * dot factor + dashes.
Example: "1 2' 3 | 5_ 5_ 6-{trill} |." (dashes are written on their digit).
"""

import re
from fractions import Fraction

from ..events import MAJOR
from .model import Anchor, Boundary, Mark, WScore

WORD = re.compile(r"^(#|b|n)?([0-7])([',]*)(_*)(\.*)(-*)((?:\{\w+\})*)$")
SIGN = {"#": "sharp", "b": "flat", "n": "natural", None: "none"}
ALTER = {"#": 1, "b": -1, "n": 0, None: 0}


def make(text, score_id="fx", side="reference", capabilities=None, id_prefix="a"):
    anchors, boundaries, marks = [], [], []
    start = end = None
    pending_bar = None
    for w in text.split():
        if re.fullmatch(r"\|\|?|\|\.", w):
            if not anchors:
                start = w
            else:
                pending_bar = w
            continue
        m = WORD.match(w)
        if not m:
            raise ValueError(f"bad fixture word {w!r}")
        sign, digit, octv, under, dots, dashes, mk = m.groups()
        digit = int(digit)
        up, down = octv.count("'"), octv.count(",")
        u, d, k = len(under), len(dots), len(dashes)
        dur = Fraction(1, 2 ** u) * (2 - Fraction(1, 2 ** d)) + k
        rel = None if digit == 0 else 12 * (up - down) + MAJOR[digit - 1] + ALTER[sign]
        a = Anchor(id=f"{id_prefix}{len(anchors) + 1}", kind="rest" if digit == 0 else "note", digit=digit,
                   octave_up=up, octave_down=down, accidental=SIGN[sign], underline=u, aug_dots=d, dashes=k,
                   rel=rel, dur=dur, src=w)
        if pending_bar:
            boundaries.append(Boundary(anchors[-1].id, a.id, pending_bar))
            pending_bar = None
        anchors.append(a)
        for t in re.findall(r"\{(\w+)\}", mk):
            marks.append(Mark(id=f"m{len(marks) + 1}", type=t, target=a.id))
    end = pending_bar
    return WScore(score_id=score_id, side=side, anchors=anchors, boundaries=boundaries, marks=marks,
                  start_barline=start, end_barline=end, capabilities=capabilities or {})
