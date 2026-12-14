"""The dizi technique legend (encodings/legend/dizi_marks.json) and what the MEI profile writes for each of its types.

  load_legend()          the legend rows, each with its types (type, glyph, record_as)
  example(t, record_as)  a two-note W score (+ case record) carrying one mark or relation of type t on 5 6
                         (grace: one grace note 3 before 6, or two, 1 2, for 复倚音)
  mei_of(t, record_as)   (MEI fragment for that mark/relation, round-trip ok, MEI text) from jianpu_eval.jner.mei

The fragment is cut from the output of to_mei, not written by hand, so the table shows what the profile really
writes. Round-trip ok means from_mei gives back the same mark type and target (or the same case relation).
"""

import json
import re
import xml.etree.ElementTree as ET
from fractions import Fraction
from pathlib import Path

from .mei import CASE_SCHEMA, NS, XML_ID, from_mei, to_mei
from .model import Anchor, Mark, WScore

ROOT = Path(__file__).resolve().parents[3]
LEGEND = ROOT / "encodings" / "legend" / "dizi_marks.json"
RECORD_AS = ("mark", "scope", "gap", "grace")


def load_legend(path=LEGEND):
    return json.load(open(path, encoding="utf-8"))


def example(t, record_as):
    if record_as not in RECORD_AS:
        raise ValueError(f"record_as {record_as!r}")
    w = WScore(score_id=f"legend-{t}", side="reference", tonic="C",
               anchors=[Anchor("a1", "note", digit=5, rel=7, dur=Fraction(1)),
                        Anchor("a2", "note", digit=6, rel=9, dur=Fraction(1))])
    case = None
    if record_as == "mark":
        w.marks.append(Mark("m1", t, "a1"))
    elif record_as == "scope":
        case = {"schema": CASE_SCHEMA, "score_id": w.score_id,
                "relations": [{"id": "r1", "kind": "scope", "type": t, "start": "a1", "end": "a2", "cert": "high"}]}
    elif record_as == "gap":
        case = {"schema": CASE_SCHEMA, "score_id": w.score_id,
                "relations": [{"id": "r1", "kind": "gap", "type": t, "after": "a1", "bar": None, "cert": "high"}]}
    else:
        digits = [1, 2] if t == "复倚音" else [3]
        notes = [{"id": f"g{k + 1}", "digit": d, "octave_up": 0, "octave_down": 0, "accidental": "none",
                  "underline": 0, "bbox": None} for k, d in enumerate(digits)]
        case = {"schema": CASE_SCHEMA, "score_id": w.score_id, "relations": [
            {"id": "r1", "kind": "grace", "type": t, "target": "a2", "side": "before", "notes": notes, "cert": "high"}]}
    return w, case


def mei_of(t, record_as):
    w, case = example(t, record_as)
    text, _ = to_mei(w, case)
    mid = "m1" if record_as == "mark" else "r1"
    el = next(e for e in ET.fromstring(text).iter() if e.get(XML_ID) == mid)
    el.tail = None
    frag = re.sub(r'\s+xmlns(:\w+)?="[^"]+"', "", ET.tostring(el, encoding="unicode"))
    back, case_back, _ = from_mei(text)
    if record_as == "mark":
        ok = [(m.type, m.target) for m in back.marks] == [(t, "a1")]
    else:
        ok = not back.marks and (case_back or {}).get("relations") == case["relations"]
    return frag, ok, text
