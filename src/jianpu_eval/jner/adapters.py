"""Each OMR system's output -> written view W (jianpu_eval.jner.model). Adapters never read the label.

Capabilities (what each output can say at all; docs: experiments/jner_v01/capability_matrix.md):

  dolce        pred.123, its own text format. Every written part is a count of glyphs dolce detected
               (dolce's src/omr/jianpu.ts, todoc.ts, abcfamily/emit123.ts). Token: [!mark!...] [#|b|n] digit
               ['|,]* _* .* -*, bar lines | || |] ... . rel and dur are taken from dolce's own parse of the same
               text (pred_doc.json via dolce's parse123), matched one to one with the tokens.
               Not output: trill (no detector). Limits kept as they are: at most one augmentation dot; dashes
               after a rest are re-spelled as extra 0 digits by the emitter (todoc.ts:320-322).
  renaissance  processed_page.json written by projects/_helpers/renaissance/dump_page.py from the in-memory
               page model its MusicXML is built from: per digit the above/below/right dot counts, underline
               count, attached dashes and duration; bar lines in line order. Not output: accidentals, marks.
               Its bar lines all carry type "normal" (no type classifier); read as "|".
  orpheus      output/dump/output<index>.json written by projects/_helpers/orpheusnet/harness_dump.py: per
               column the middle class and setDown's octave/duration (lower dots, underlines), and SetUp's
               up-band symbols. W is rebuilt with ArrangeLine/SetUp's own rules (NoteProcess.py) but keeping
               each written digit as an anchor (ties are not merged). Not output: bar lines, marks, naturals.
               A failed run is an empty prediction, as in round 1, even if the dump holds partial lines.
"""

import json
import re
from fractions import Fraction

from ..adapters import _spelling, read_dolce_doc
from ..events import MAJOR
from .model import Anchor, Boundary, Mark, WScore

CAPS = {
    "dolce": {"mark:trill": "unsupported"},
    "renaissance": {"accidental": "unsupported", "mark:trill": "unsupported", "mark:fermata": "unsupported",
                    "mark:staccato": "unsupported"},
    "orpheus": {"barline": "unsupported", "mark:trill": "unsupported", "mark:fermata": "unsupported",
                "mark:staccato": "unsupported"},
}
SYSTEM_FAMILY = {"dolce": "dolce", "renaissance": "renaissance", "renaissance-t0.70": "renaissance",
                 "orpheus-cnn": "orpheus", "orpheus-resnet": "orpheus"}


class AdapterError(RuntimeError):
    """The output exists but this adapter could not read it: fix the adapter, do not score the run."""


def caps(system):
    return dict(CAPS[SYSTEM_FAMILY[system]])


def empty(score_id, system, status):
    return WScore(score_id=score_id, side="prediction", capabilities=caps(system), status={"run_status": status},
                  provenance={"system": system})


# ---------------------------------------------------------------- dolce

D_CHORD = re.compile(r"^[A-G][#b]?[A-Za-z0-9#+\-°ø()]*(?:/[A-G][#b]?)?$")  # dolce's BARE_CHORD_RE (dialect123.ts)
D_TOKEN = re.compile(r"^((?:![^!]+!)*)(##|bb|#|b|n)?([0-7])([',]*)(_*)(\.*)(-*)$")
D_BAR = {"|": "|", "||": "||", "|]": "|.", "[|]": "[|]", ":|": ":|", "|:": "|:", "::|": "::|", "|::": "|::",
         ".|": ".|", "[|": "[|"}
D_SIGN = {"#": "sharp", "b": "flat", "n": "natural", "##": "double-sharp", "bb": "double-flat", None: "none"}
D_MARK = {"fermata": "fermata", "staccato": "staccato", "tr": "trill", "trill": "trill"}


def read_dolce_123(score_id, path_123, path_doc):
    text = open(path_123, encoding="utf-8").read()
    anchors, boundaries, marks, other = [], [], [], []
    tonic = meter = None
    start_bar = end_bar = None
    pending_bar = None
    pending_marks = []
    skipped = {"grace": 0, "text": 0, "endings": 0, "chord_symbols": 0}
    for line in text.split("\n"):
        s = line.strip()
        if not s or s.startswith("%"):
            continue
        if re.match(r"^[A-Za-z]:", s):
            if s.startswith("K:"):
                m = re.search(r"1=(\S+)", s)
                tonic = _spelling(m.group(1)) if m else None
            elif s.startswith("M:"):
                meter = s[2:].strip()
            continue
        s = re.sub(r"\{[^}]*\}", lambda m: skipped.__setitem__("grace", skipped["grace"] + 1) or " ", s)
        s = re.sub(r'"[^"]*"', lambda m: skipped.__setitem__("text", skipped["text"] + 1) or " ", s)
        for tok in s.split():
            tok = tok.replace("(", "").replace(")", "")
            if not tok or tok in ("$", "$$", "~"):
                continue
            if tok in D_BAR:
                if anchors:
                    pending_bar = D_BAR[tok]
                else:
                    start_bar = D_BAR[tok]
                continue
            if re.fullmatch(r"\[\d", tok):
                skipped["endings"] += 1
                continue
            if D_CHORD.match(tok):  # a chord name in dolce's 123 dialect, not a note
                skipped["chord_symbols"] += 1
                continue
            if re.fullmatch(r"(![^!]+!)+", tok):
                pending_marks += re.findall(r"!([^!]+)!", tok)
                continue
            m = D_TOKEN.match(tok)
            if not m:
                raise AdapterError(f"dolce token {tok!r} not understood")
            mk, sign, digit, octv, under, dots, dashes = m.groups()
            pending_marks += re.findall(r"!([^!]+)!", mk)
            d = int(digit)
            a = Anchor(id=f"p{len(anchors) + 1}", kind="rest" if d == 0 else "note", digit=d,
                       octave_up=octv.count("'"), octave_down=octv.count(","), accidental=D_SIGN[sign],
                       underline=len(under), aug_dots=len(dots), dashes=len(dashes), src=tok)
            if pending_bar:
                boundaries.append(Boundary(anchors[-1].id, a.id, pending_bar))
                pending_bar = None
            anchors.append(a)
            for name in pending_marks:
                t = D_MARK.get(name, name)
                (marks if t in ("fermata", "staccato", "trill") else other).append(
                    Mark(id=f"m{len(marks) + len(other) + 1}", type=t, target=a.id, src=f"!{name}!"))
            pending_marks = []
    end_bar = pending_bar
    # rel and dur from dolce's own parse of the same text (jianpu_eval.adapters.read_dolce_doc)
    ev = read_dolce_doc(path_doc).events
    if len(ev) != len(anchors):
        raise AdapterError(f"dolce: {len(anchors)} tokens but parse123 gives {len(ev)} events")
    for a, e in zip(anchors, ev):
        if (a.kind == "rest") != (e.kind == "rest"):
            raise AdapterError(f"dolce: token {a.src} vs parse123 {e.kind}")
        a.rel, a.dur = e.rel, e.dur
    return WScore(score_id=score_id, side="prediction", anchors=anchors, boundaries=boundaries,
                  marks=marks + other, start_barline=start_bar, end_barline=end_bar, tonic=tonic, meter=meter,
                  capabilities=caps("dolce"), status={"run_status": "success"},
                  provenance={"system": "dolce", "skipped": skipped})


# ---------------------------------------------------------------- Renaissance

def read_renaissance_dump(score_id, path, system="renaissance"):
    d = json.load(open(path, encoding="utf-8"))
    if len(d["pages"]) != 1:
        raise AdapterError(f"renaissance: {len(d['pages'])} pages in the dump")
    page = d["pages"][0]
    anchors, boundaries = [], []
    start_bar = end_bar = None
    pending_bar = None
    unowned = 0
    for line in page["lines"]:
        for e in line["elements"]:
            if e["type"] == "barline":
                t = {"normal": "|", "double": "||", "end": "|."}.get(e.get("barline_type"), e.get("barline_type"))
                if anchors:
                    pending_bar = t
                else:
                    start_bar = t
            elif e["type"] == "bar":
                unowned += e.get("owner") is None
            elif e["type"] == "digit":
                dg = int(e["digit"])
                up, down = e["above"], e["below"]
                dur = Fraction(e["duration"]).limit_denominator(64) if e["duration"] is not None else None
                a = Anchor(id=f"p{len(anchors) + 1}", kind="rest" if dg == 0 else "note", digit=dg,
                           octave_up=up, octave_down=down, accidental=None, underline=e["uline"],
                           aug_dots=e["right"], dashes=e["dashes"],
                           rel=None if dg == 0 else 12 * (up - down) + MAJOR[dg - 1], dur=dur,
                           src=f"{dg}^{up}v{down}_{e['uline']}.{e['right']}-{e['dashes']}")
                if pending_bar:
                    boundaries.append(Boundary(anchors[-1].id, a.id, pending_bar))
                    pending_bar = None
                anchors.append(a)
    end_bar = pending_bar
    return WScore(score_id=score_id, side="prediction", anchors=anchors, boundaries=boundaries,
                  start_barline=start_bar, end_barline=end_bar, tonic=None, meter=None,
                  capabilities=caps(system), status={"run_status": "success"},
                  provenance={"system": system, "unattached_dashes": unowned,
                              "digits_outside_lines": page.get("digits_outside_lines"),
                              "note": "key and meter are not read (always 1=C, 4/4 in its MusicXML)"})


# ---------------------------------------------------------------- OrpheusNet

def read_orpheus_dump(score_id, path, system="orpheus-cnn"):
    d = json.load(open(path, encoding="utf-8"))
    anchors = []
    accompany = False
    for line in d["lines"]:
        cols = [dict(c) for c in line["columns"]]
        n = len(cols)
        for c in cols:
            c.update(isnote=True, up=0, aug=0, dashes=0, sign="none", dur_mult=Fraction(1))
        # ArrangeLine (NoteProcess.py), keeping counts instead of folding them into octave/duration
        i = 0
        while i < n:
            name = cols[i]["name"]
            if name in ("(", ")", "breath", "repeat"):
                cols[i]["isnote"] = False
                if name == "(":
                    accompany = True
                elif name == ")":
                    if not accompany:
                        cols[i]["name"], cols[i]["isnote"] = "1", True
                    else:
                        accompany = False
                i += 1
            elif name in ("sharp", "flat"):
                if i + 1 < n:
                    cols[i + 1]["sign"] = name
                cols[i]["isnote"] = False
                i += 1
            elif name == "dot":
                double = i + 1 < n and cols[i + 1]["name"] == "dot"
                if i >= 1:
                    cols[i - 1]["aug"] += 2 if double else 1
                cols[i]["isnote"] = False
                if double:
                    cols[i + 1]["isnote"] = False
                i += 2 if double else 1
            elif name == "dash":
                j = i - 1
                while j >= 0 and not cols[j]["isnote"]:
                    j -= 1
                if j >= 0:
                    cols[j]["dashes"] += 1
                cols[i]["isnote"] = False
                i += 1
            else:
                i += 1
        # SetUp: up dots on their target column (-1 is Python's last column, as upstream); a fermata
        # (tie with no ends) makes the next up dot lengthen the note instead of raising it
        extension = False
        for target, symbol in line.get("up") or []:
            if symbol == "dot" and isinstance(target, int):
                cols[target]["up"] += 1
        for target, symbol in line.get("up") or []:
            if extension and symbol == "dot" and isinstance(target, int):
                cols[target]["up"] -= 1
                cols[target]["dur_mult"] *= 2
                extension = False
            if symbol == "tie" and isinstance(target, list):
                left, right = target
                if left == -1 and right == -1:
                    extension = True
                elif left == right and left != -1:
                    cols[left]["up"] += 1
        for c in cols:
            if not c["isnote"] or not re.fullmatch("[0-7]", str(c["name"])):
                continue
            dg = int(c["name"])
            down = 4 - c["octave"]
            under = _log2_inv(c["duration"])
            shift = {"sharp": 1, "flat": -1}.get(c["sign"], 0)
            base = Fraction(1, 2 ** under) * {0: 1, 1: Fraction(3, 2), 2: Fraction(7, 4)}.get(c["aug"], 1)
            dur = (base + c["dashes"]) * c["dur_mult"]
            anchors.append(Anchor(id=f"p{len(anchors) + 1}", kind="rest" if dg == 0 else "note", digit=dg,
                                  octave_up=c["up"], octave_down=down, accidental=c["sign"], underline=under,
                                  aug_dots=c["aug"], dashes=c["dashes"],
                                  rel=None if dg == 0 else 12 * (c["up"] - down) + MAJOR[dg - 1] + shift,
                                  dur=dur, src=c["name"]))
    return WScore(score_id=score_id, side="prediction", anchors=anchors,
                  tonic=d.get("key") if d.get("key_source") == "MetaNet" else None,
                  capabilities=caps(system), status={"run_status": "success"},
                  provenance={"system": system, "key_source": d.get("key_source"),
                              "note": "ties not merged; each written digit is an anchor"})


def _log2_inv(duration):
    """Underline count from setDown's duration 0.5 ** k."""
    f = Fraction(duration).limit_denominator(1 << 12)
    k = 0
    while f < 1:
        f *= 2
        k += 1
    if f != 1:
        raise AdapterError(f"orpheus: duration {duration} is not a power of 1/2 before ArrangeLine")
    return k
