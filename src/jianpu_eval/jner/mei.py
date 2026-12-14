"""MEI 5.1 reference profile jp-mei/0.3 (docs/mei_profile.md): the written view W to MEI and back.

  to_mei(w, case=None)   W score (+ optional case record of relations W cannot hold) -> MEI text
  from_mei(text)         MEI text -> (W score, case record, warnings); reads jp-mei/0.1, 0.2 and 0.3 files

What goes where (docs/mei_profile.md §3 has the full table):
  native MEI          anchor id (xml:id), note/rest, digit (note/@deg), derived pitch (@pname @oct @accid.ges,
                      octave by the convention below), derived duration (@dur @dots), 1=X (keySig/@pname
                      @accid), meter (meterSig), bar lines (measure/@left @right), trill, fermata, breath (on the
                      note it follows), staccato, tenuto, accent, slur and tie scopes, bbox (facsimile zones,
                      integer pixels), grace notes of the case record (graceGrp @attach, @grace="unknown")
  project vocabulary  the written jianpu units as @type tokens jp.<key>.<value> on note/rest; mark types MEI has
                      no 1:1 element for, marks without a known target, and uncertain targets (@type on
                      mordent/annot); since 0.2, annotation text: the `note` of anchors and marks, the `basis`
                      of case relations (why a target, scope or certainty was recorded) and the case record's
                      `header_text`, each one <annot> in fileDesc/notesStmt whose @plist names its owner
                      (jp.text.note / jp.text.basis / jp.text.header)
  opaque              side, capabilities, status, provenance, review: one JSON object in meiHead/extMeta
  not carried         src of anchors and marks (source tokens for reports)

The printed accidental (jp.acc.*) and the sounding one (@accid.ges) are kept apart on purpose: MEI's written
@accid is never used, because a jianpu sign alters the degree, not the letter (b7 in 1=D sounds C natural).
Octave convention: the un-dotted tonic is written in octave 4 (1=Bb -> 1 is Bb4). This is not the source
register; W does not record one.
"""

import json
import xml.etree.ElementTree as ET
from fractions import Fraction

from .model import ACCIDENTALS, Anchor, Boundary, Mark, WScore

PROFILE = "jp-mei/0.3"
READABLE = ("jp-mei/0.1", "jp-mei/0.2", PROFILE)  # 0.2 = 0.1 + annotation text; 0.3 = 0.2 with graceGrp/@attach fixed
MEI_VERSION = "5.1"
CASE_SCHEMA = "jner-case-rel/0.1"
NS = "http://www.music-encoding.org/ns/mei"
XML_ID = "{http://www.w3.org/XML/1998/namespace}id"
ET.register_namespace("", NS)

LETTERS = "cdefgab"
NATURAL = [0, 2, 4, 5, 7, 9, 11]
GES = {-2: "ff", -1: "f", 0: "n", 1: "s", 2: "ss"}
GES_ALTER = {v: k for k, v in GES.items()}
TONIC_ALTER = {"": 0, "b": -1, "#": 1, "bb": -2, "##": 2}
REF_OCTAVE = 4
BARS = {"|": "single", "||": "dbl", "|.": "end", ".|:": "rptstart", ":|.": "rptend", ":|:": "rptboth"}
BARS_BACK = {v: k for k, v in BARS.items()}
DUR_NAMES = {Fraction(16): "long", Fraction(8): "breve", **{Fraction(4, 2 ** k): str(2 ** k) for k in range(8)}}
DUR_BACK = {v: k for k, v in DUR_NAMES.items()}
ARTIC = {"staccato": "stacc", "tenuto": "ten", "accent": "acc"}
ARTIC_BACK = {v: k for k, v in ARTIC.items()}
CONTROL = {"trill": "trill", "fermata": "fermata", "breath": "breath"}   # W type -> MEI element, 1:1
SCOPES = ("slur", "tie")                                     # case-record scope types with a native element
CERTS = ("high", "medium", "low", "unknown")
GAP_MARKS = ("breath",)                                      # case-record gap types with a native element
BAR_SIDES = ("before", "after")                              # a gap mark's side of a bar line in that gap
# graceGrp/@attach names the event the group is attached to (MEI 5.1: "pre" = the preceding event, i.e. a
# Nachschlag; "post" = the following event). Grace notes printed before their main note attach to the following
# event. jp-mei/0.1 and 0.2 wrote the two values the other way round; the reader still reads those files.
GRACE_SIDES = {"before": "post", "after": "pre"}
GRACE_SIDES_LEGACY = {"before": "pre", "after": "post"}      # jp-mei/0.1, 0.2
GRACE_KEYS = ("digit", "octave_up", "octave_down", "accidental", "underline")   # written fields of a grace note
VIA_TOKEN = {"prall": ("mordent", {"form": "upper"})}        # mapped element, W type kept in @type
# written fields as jp.<key>.<value> tokens (digit is native @deg on notes, implied 0 by <rest>)
TOKEN_KEY = {"octave_up": "up", "octave_down": "down", "accidental": "acc", "underline": "ul",
             "aug_dots": "aug", "dashes": "dash"}
FIELD_OF_KEY = {v: k for k, v in TOKEN_KEY.items()}
OPAQUE = ("side", "capabilities", "status", "provenance", "review")
# annotation text (0.2): <annot type="jp.text.<kind>" plist="#owner">text</annot> in fileDesc/notesStmt
TEXT_NOTE, TEXT_BASIS, TEXT_HEADER = "jp.text.note", "jp.text.basis", "jp.text.header"


def xml_text_problem(s):
    """Why text `s` cannot be element content of an XML 1.0 file unchanged (None = it can)."""
    if "\r" in s:
        return "carriage return (XML parsers read it back as a line feed)"
    for c in s:
        o = ord(c)
        if (o < 0x20 and c not in "\t\n") or 0xD800 <= o <= 0xDFFF or o in (0xFFFE, 0xFFFF):
            return f"character U+{o:04X} is not allowed in XML 1.0"
    return None


def q(tag):
    return f"{{{NS}}}{tag}"


def sub(parent, tag, attrs=None, text=None, **kw):
    e = ET.SubElement(parent, q(tag), {k: str(v) for k, v in {**(attrs or {}), **kw}.items() if v is not None})
    if text is not None:
        e.text = text
    return e


# ------------------------------------------------------------------------------------------- pitch and duration

def parse_tonic(tonic):
    """'Bb' -> (letter index, alteration); None if the 1=X text is missing or not a plain letter + signs."""
    if not tonic or tonic[0].lower() not in LETTERS or tonic[1:] not in TONIC_ALTER:
        return None
    return LETTERS.index(tonic[0].lower()), TONIC_ALTER[tonic[1:]]


def tonic_midi(t):
    return 12 * (REF_OCTAVE + 1) + NATURAL[t[0]] + t[1]


def spell(tonic, digit, rel):
    """Sounding pitch of degree `digit` at `rel` semitones above the tonic, spelled on the digit's letter:
    (pname, oct, accid.ges), or None if it needs more than a double sharp/flat on that letter."""
    letter = (tonic[0] + digit - 1) % 7
    m = tonic_midi(tonic) + rel
    alter = (m - NATURAL[letter] + 6) % 12 - 6
    if alter not in GES:
        return None
    return LETTERS[letter], (m - NATURAL[letter] - alter) // 12 - 1, GES[alter]


def unspell(tonic, pname, octv, ges):
    return 12 * (int(octv) + 1) + NATURAL[LETTERS.index(pname)] + GES_ALTER[ges] - tonic_midi(tonic)


def western_dur(dur):
    """Crotchets -> (@dur, @dots) for a single Western value, or None."""
    for dots in range(4):
        base = dur / (2 - Fraction(1, 2 ** dots))
        if base in DUR_NAMES:
            return DUR_NAMES[base], dots
    return None


# ------------------------------------------------------------------------------------------------- W -> MEI

def to_mei(w, case=None):
    """MEI text for W score `w`; `case` is an optional case record (CASE_SCHEMA) of relations W cannot hold.
    Returns (text, warnings). Warnings name every value the MEI does not carry."""
    warn = []
    tonic = parse_tonic(w.tonic)
    if w.tonic is not None and tonic is None:
        warn.append(f"tonic {w.tonic!r} not parsed; kept nowhere")
    rels = (case or {}).get("relations", [])
    ids = [a.id for a in w.anchors] + [m.id for m in w.marks] + [r["id"] for r in rels] + \
        [n.get("id") for r in rels if r.get("kind") == "grace" for n in r.get("notes", [])]
    if len(set(ids)) != len(ids):
        raise ValueError("anchor, mark, relation and grace-note ids must be unique together (they become xml:id)")
    errs = validate_case(case, w) if case else []
    if errs:
        raise ValueError("case record: " + "; ".join(errs))
    graces = {}                                                  # (target, side) -> grace relations
    for r in rels:
        if r["kind"] == "grace":
            graces.setdefault((r["target"], r["side"]), []).append(r)

    root = ET.Element(q("mei"), {"meiversion": MEI_VERSION})
    head = sub(root, "meiHead")
    fd = sub(head, "fileDesc")
    sub(sub(fd, "titleStmt"), "title", text=w.score_id)
    sub(fd, "pubStmt")
    notes_stmt = None
    enc = sub(head, "encodingDesc")
    sub(sub(enc, "projectDesc"), "p", text=f"Profile {PROFILE} (docs/mei_profile.md). Written jianpu units are "
        f"@type tokens jp.<key>.<value>; @pname/@oct/@accid.ges/@dur/@dots are derived content. Octave "
        f"convention: un-dotted 1 = tonic in octave {REF_OCTAVE}; not the source register.")
    ext = sub(head, "extMeta")
    ext.text = json.dumps({"profile": PROFILE, **{k: getattr(w, k) for k in OPAQUE}}, ensure_ascii=False)

    music = sub(root, "music")
    zones = [(a.id, a.bbox) for a in w.anchors if a.bbox is not None] + \
        [(n["id"], n["bbox"]) for r in rels if r["kind"] == "grace" for n in r["notes"] if n.get("bbox")]
    if zones:
        surface = sub(sub(music, "facsimile"), "surface", {XML_ID: "surface1"})
        for zid, bbox in zones:
            x0, y0, x1, y1 = bbox
            sub(surface, "zone", {XML_ID: f"z-{zid}"}, ulx=int(x0 // 1), uly=int(y0 // 1),
                lrx=-int(-x1 // 1), lry=-int(-y1 // 1))
            if any(v != int(v) for v in bbox):
                warn.append(f"{zid}: bbox rounded outward to integer pixels")
    score = sub(sub(sub(music, "body"), "mdiv"), "score")
    sd = sub(score, "scoreDef")
    sdef = sub(sub(sd, "staffGrp"), "staffDef", n=1, lines=1, **{"lines.visible": "false"})
    if tonic is not None:
        sub(sdef, "keySig", pname=LETTERS[tonic[0]], accid=GES[tonic[1]] if tonic[1] else None)
    if w.meter is not None:
        count, unit = w.meter.split("/")
        sub(sdef, "meterSig", count=count, unit=unit)
    section = sub(score, "section")

    bars = {(b.left, b.right): b.type for b in w.boundaries}
    measures, current = [], []
    for k, a in enumerate(w.anchors):
        current.append(a)
        nxt = w.anchors[k + 1].id if k + 1 < len(w.anchors) else None
        if nxt is None or (a.id, nxt) in bars:
            measures.append((current, bars.get((a.id, nxt), w.end_barline if nxt is None else None)))
            current = []
    if not w.anchors:
        measures.append(([], w.end_barline))
    where = {}                                    # anchor or grace-note id -> (measure element, note element)
    for k, (group, right) in enumerate(measures):
        if right is not None and right not in BARS:
            warn.append(f"bar line {right!r} has no MEI @right value; lost")
        left = w.start_barline if k == 0 else None
        if left is not None and left not in BARS:
            warn.append(f"start bar line {left!r} has no MEI @left value; lost")
        meas = sub(section, "measure", left=BARS.get(left), right=BARS.get(right))
        layer = sub(sub(meas, "staff", n=1), "layer", n=1)
        for a in group:
            for r in graces.get((a.id, "before"), []):
                grace_group(layer, r, meas, where)
            where[a.id] = (meas, anchor_element(layer, a, tonic, warn))
            for r in graces.get((a.id, "after"), []):
                grace_group(layer, r, meas, where)

    def notes_stmt_of():                                          # created only when an annot needs it
        nonlocal notes_stmt
        if notes_stmt is None:
            notes_stmt = ET.Element(q("notesStmt"))
            fd.insert(list(fd).index(fd.find(q("pubStmt"))) + 1, notes_stmt)
        return notes_stmt

    for m in w.marks:
        mark_element(m, where, warn, notes_stmt_of)
    for r in rels:
        if r["kind"] != "grace":
            relation_element(r, where, warn, notes_stmt_of)
        else:
            extra = set(r) - {"id", "kind", "type", "target", "side", "notes", "cert", "basis"}
            extra -= {k for k in extra if r[k] in (None, "", [])}
            if extra:
                warn.append(f"relation {r['id']}: {sorted(extra)} not carried")
    texts = [(TEXT_NOTE, a.id, a.note) for a in w.anchors] + [(TEXT_NOTE, m.id, m.note) for m in w.marks] + \
        [(TEXT_BASIS, r["id"], r.get("basis")) for r in rels] + [(TEXT_HEADER, None, (case or {}).get("header_text"))]
    for kind, owner, s in texts:
        text_annot(kind, owner, s, warn, notes_stmt_of)
    for k in sorted(set(case or {}) - {"schema", "score_id", "relations", "header_text"}):
        if (case or {}).get(k) not in (None, "", [], {}):
            warn.append(f"case record field {k!r} not carried")

    for a in w.anchors:
        if a.src:
            warn.append(f"{a.id}: src text not carried")
    for m in w.marks:
        if m.src:
            warn.append(f"mark {m.id}: src text not carried")
    ET.indent(root, space=" ")
    text = ET.tostring(root, encoding="unicode")
    pi = ('<?xml version="1.0" encoding="UTF-8"?>\n<?xml-model href="https://music-encoding.org/schema/5.1/'
          'mei-all.rng" type="application/xml" schematypens="http://relaxng.org/ns/structure/1.0"?>\n')
    return pi + text + "\n", warn


def anchor_element(layer, a, tonic, warn):
    tokens = [f"jp.{TOKEN_KEY[f]}.{'null' if getattr(a, f) is None else getattr(a, f)}" for f in TOKEN_KEY]
    attrs = {XML_ID: a.id}
    if a.kind == "note":
        attrs["deg"] = a.digit
        if a.rel is not None:
            s = spell(tonic, a.digit, a.rel) if tonic is not None and a.digit is not None else None
            if s is None:
                warn.append(f"{a.id}: rel {a.rel} not spelled (no tonic, no digit, or beyond double accidental); lost")
            else:
                attrs["pname"], attrs["oct"], attrs["accid.ges"] = s
    elif a.digit is None:
        tokens.append("jp.digit.null")
    if a.dur is not None:
        wd = western_dur(a.dur)
        if wd is None:
            warn.append(f"{a.id}: dur {a.dur} is not a single Western value; lost")
        else:
            attrs["dur"], attrs["dots"] = wd[0], wd[1] or None
    if a.bbox is not None:
        attrs["facs"] = f"#z-{a.id}"
    attrs["type"] = " ".join(tokens)
    return sub(layer, a.kind, attrs)


def text_annot(kind, owner, s, warn, notes_stmt):
    """Annotation text `s` of `owner` (an anchor, mark or case-relation id; None for the header) as
    <annot type=kind plist="#owner">s</annot> in notesStmt. Empty or missing text writes nothing; text XML cannot
    hold unchanged is not written and the writer says so."""
    if s is None or s == "":
        return
    what = f"{owner}: {kind}" if owner else kind
    if not isinstance(s, str):
        warn.append(f"{what}: {s!r} is not text; not carried")
        return
    problem = xml_text_problem(s)
    if problem:
        warn.append(f"{what}: {problem}; text not carried")
        return
    sub(notes_stmt(), "annot", {"type": kind, "plist": f"#{owner}" if owner else None}, text=s)


def mark_element(m, where, warn, notes_stmt):
    if m.target is None:
        sub(notes_stmt(), "annot", {XML_ID: m.id, "type": f"jp.mark.{m.type} jp.target.unknown"})
        return
    meas, el = where[m.target]
    attach(meas, el, m.id, m.type, m.target)


def attach(container, el, mid, typ, target, artic_ok=True):
    """The element for mark `typ` on anchor `target`: artic inside the note, else a control event in
    `container` (a measure, or an unclear inside a choice)."""
    if typ in ARTIC and el.tag == q("note") and artic_ok:
        return sub(el, "artic", {XML_ID: mid, "artic": ARTIC[typ]})
    if typ in CONTROL:
        return sub(container, CONTROL[typ], {XML_ID: mid, "startid": f"#{target}", "staff": 1})
    if typ in VIA_TOKEN:
        tag, extra = VIA_TOKEN[typ]
        return sub(container, tag, {XML_ID: mid, "startid": f"#{target}", "staff": 1, **extra,
                                    "type": f"jp.mark.{typ}"})
    return sub(container, "annot", {XML_ID: mid, "plist": f"#{target}", "type": f"jp.mark.{typ} jp.target.single"})


def grace_group(layer, r, meas, where):
    """Grace notes of case relation r (kind grace), next to their main note in the layer. @grace="unknown": the
    profile makes no claim about which note the grace notes take their time from. The written fields are the same
    jp.* tokens as on anchors; a grace note has no derived pitch or duration."""
    cert = r.get("cert", "high")
    parent = layer if cert == "high" else sub(layer, "unclear", cert=cert)
    g = sub(parent, "graceGrp", {XML_ID: r["id"], "grace": "unknown", "attach": GRACE_SIDES[r["side"]],
                                 "type": f"jp.mark.{r['type']}"})
    for n in r["notes"]:
        tokens = [f"jp.{TOKEN_KEY[f]}.{'null' if n.get(f) is None else n[f]}" for f in GRACE_KEYS if f != "digit"]
        where[n["id"]] = (meas, sub(g, "note", {XML_ID: n["id"], "deg": n.get("digit"),
                                                "facs": f"#z-{n['id']}" if n.get("bbox") else None,
                                                "type": " ".join(tokens + (["jp.digit.null"] if n.get("digit") is None else []))}))
    return g


def relation_element(r, where, warn, notes_stmt):
    """Case-record relations (W has no field for them): scopes; attachments whose target is one of several
    candidates; and gap marks (e.g. a breath mark printed between two notes or before a bar line, attached to no
    note). MEI 5.1 allows @cert only on editorial elements, so certainty is an <unclear cert> wrapper: a scope or
    gap mark is wrapped when its cert is not "high"; candidates are a <choice> of one <unclear> per target.
    A gap mark is written with @startid = the anchor whose following gap holds it (or that anchor's last after-grace
    note, when the mark is printed after the grace notes, as a breath after a 赠音), and the tokens jp.gap.after
    (+ jp.bar.before / jp.bar.after when that gap has a bar line): the startid names a place, not an attachment."""
    cert = r.get("cert", "high")
    if r["kind"] == "scope":
        meas = where[r["start"]][0]
        container = meas if cert == "high" else sub(meas, "unclear", cert=cert)
        attrs = {XML_ID: r["id"], "startid": f"#{r['start']}", "endid": f"#{r['end']}"}
        if r["type"] in SCOPES:
            sub(container, r["type"], {**attrs, "staff": 1})
        else:
            sub(container, "annot", {**attrs, "type": f"jp.scope.{r['type']}"})
    elif r["kind"] == "gap":
        meas = where[r["after"]][0]
        container = meas if cert == "high" else sub(meas, "unclear", cert=cert)
        tokens = "jp.gap.after" + (f" jp.bar.{r['bar']}" if r.get("bar") else "")
        if r["type"] in GAP_MARKS:
            sub(container, r["type"], {XML_ID: r["id"], "startid": f"#{r['after']}", "staff": 1, "type": tokens})
        else:
            sub(container, "annot", {XML_ID: r["id"], "plist": f"#{r['after']}",
                                     "type": f"jp.mark.{r['type']} {tokens}"})
    elif r["kind"] == "attachment" and r.get("candidates"):
        choice = sub(where[r["candidates"][0]][0], "choice", {XML_ID: r["id"]})
        for k, t in enumerate(r["candidates"], 1):
            attach(sub(choice, "unclear", cert=cert), where[t][1], f"{r['id']}-{k}", r["type"], t, artic_ok=False)
    else:
        raise ValueError(f"relation {r['id']}: kind {r['kind']!r} not in the case-record profile")
    extra = set(r) - {"id", "kind", "type", "start", "end", "candidates", "after", "bar", "cert", "basis"}
    extra -= {k for k in extra if r[k] in (None, "", [])}
    if extra:                                                     # basis: an annot written by to_mei (0.2)
        warn.append(f"relation {r['id']}: {sorted(extra)} not carried")


def validate_case(case, w):
    """Problems of a case record against its W score (empty list = valid). Never repairs anything."""
    errs = []
    idx = w.index()
    rel_ids = [r.get("id") for r in case.get("relations", [])]
    taken = set(idx) | {m.id for m in w.marks}
    if len(set(rel_ids)) != len(rel_ids) or taken & set(rel_ids):
        errs.append("relation ids must be unique and differ from anchor and mark ids")
    note_ids = [n.get("id") for r in case.get("relations", []) if r.get("kind") == "grace" for n in r.get("notes") or []]
    if len(set(note_ids)) != len(note_ids) or (taken | set(rel_ids)) & set(note_ids):
        errs.append("grace-note ids must be unique and differ from anchor, mark and relation ids")
    pos = {a: (k, 1, 0) for a, k in idx.items()}                 # reading order of anchors and grace notes
    post_last = {}                                                # last note of an after-grace group -> its main note
    for r in case.get("relations", []):
        if r.get("kind") == "grace" and r.get("target") in idx:
            for j, n in enumerate(r.get("notes") or []):
                pos.setdefault(n.get("id"), (idx[r["target"]], 0 if r.get("side") == "before" else 2, j))
            if r.get("side") == "after" and r.get("notes"):
                post_last[r["notes"][-1].get("id")] = r["target"]
    for r in case.get("relations", []):
        rid = r.get("id")
        if not rid or not str(rid)[:1].isalpha() or not all(c.isalnum() or c in "-_." for c in str(rid)):
            errs.append(f"relation id {rid!r}: must start with a letter (it becomes an xml:id)")
        if not r.get("type") or any(c.isspace() for c in r["type"]):
            errs.append(f"{rid}: type must be one word (no spaces)")
        if r.get("cert", "high") not in CERTS:
            errs.append(f"{rid}: cert {r.get('cert')!r} not in {CERTS}")
        if r.get("kind") == "scope":                          # e.g. a slide from a grace note to its main note
            if r.get("start") not in pos or r.get("end") not in pos:
                errs.append(f"{rid}: start/end must be anchors or grace notes")
            elif pos[r["end"]] <= pos[r["start"]]:
                errs.append(f"{rid}: end must come after start")
        elif r.get("kind") == "gap":                          # after an anchor, or after its trailing grace notes
            main = post_last.get(r.get("after"), r.get("after"))
            if main not in idx:
                errs.append(f"{rid}: after must be an anchor or the last note of an after-grace group")
            else:
                k = idx[main]
                nxt = w.anchors[k + 1].id if k + 1 < len(w.anchors) else None
                has_bar = any(b.left == main for b in w.boundaries) if nxt else w.end_barline is not None
                if has_bar and r.get("bar") not in BAR_SIDES:
                    errs.append(f"{rid}: the gap after {r['after']} has a bar line; bar must be before or after")
                if not has_bar and r.get("bar") is not None:
                    errs.append(f"{rid}: the gap after {r['after']} has no bar line; bar must be empty")
        elif r.get("kind") == "grace":
            if r.get("target") not in idx or w.anchors[idx[r["target"]]].kind != "note":
                errs.append(f"{rid}: target must be a note anchor")
            if r.get("side") not in GRACE_SIDES:
                errs.append(f"{rid}: side must be before or after")
            if not r.get("notes"):
                errs.append(f"{rid}: a grace relation needs at least one grace note")
            for n in r.get("notes") or []:
                nid = n.get("id")
                if not nid or not str(nid)[:1].isalpha() or not all(c.isalnum() or c in "-_." for c in str(nid)):
                    errs.append(f"{rid}: grace-note id {nid!r} must start with a letter")
                if set(n) - {"id", "bbox", *GRACE_KEYS}:
                    errs.append(f"{rid}/{nid}: unknown fields {sorted(set(n) - {'id', 'bbox', *GRACE_KEYS})}")
                if n.get("digit") is not None and n["digit"] not in range(1, 8):
                    errs.append(f"{rid}/{nid}: digit must be 1-7")
                if n.get("accidental") is not None and n["accidental"] not in ACCIDENTALS:
                    errs.append(f"{rid}/{nid}: accidental {n['accidental']!r}")
                for f in ("octave_up", "octave_down", "underline"):
                    if n.get(f) is not None and (not isinstance(n[f], int) or n[f] < 0):
                        errs.append(f"{rid}/{nid}: {f} must be a count")
                if n.get("bbox") is not None and len(n["bbox"]) != 4:
                    errs.append(f"{rid}/{nid}: bbox must be [x0, y0, x1, y1]")
        elif r.get("kind") == "attachment":
            c = r.get("candidates") or []
            if len(c) < 2 or len(set(c)) != len(c) or any(t not in idx for t in c):
                errs.append(f"{rid}: candidates must be two or more different anchors")
        else:
            errs.append(f"{rid}: kind {r.get('kind')!r} (scope, attachment, gap or grace)")
    return errs


# ------------------------------------------------------------------------------------------------- MEI -> W

def from_mei(text):
    """(W score, case record or None, warnings) from MEI written by to_mei. Reads only what the profile defines."""
    warn = []
    root = ET.fromstring(text.encode("utf-8"))
    meta = json.loads(root.find(f"{q('meiHead')}/{q('extMeta')}").text)
    if meta.get("profile") not in READABLE:
        raise ValueError(f"not a {' / '.join(READABLE)} file")
    score_id = root.find(f".//{q('titleStmt')}/{q('title')}").text
    sdef = root.find(f".//{q('scoreDef')}//{q('staffDef')}")
    ks, ms = sdef.find(q("keySig")), sdef.find(q("meterSig"))
    tonic_text = tonic = None
    if ks is not None:
        alter = GES_ALTER.get(ks.get("accid", "n"), 0)
        tonic_text = ks.get("pname").upper() + {0: "", -1: "b", 1: "#", -2: "bb", 2: "##"}[alter]
        tonic = parse_tonic(tonic_text)
    meter = f"{ms.get('count')}/{ms.get('unit')}" if ms is not None else None
    zones = {z.get(XML_ID): [int(z.get(c)) for c in ("ulx", "uly", "lrx", "lry")] for z in root.iter(q("zone"))}

    anchors, boundaries, marks, relations = [], [], [], []
    parent = {c: p for p in root.iter() for c in p}
    in_grace = {n for g in root.iter(q("graceGrp")) for n in g.iter(q("note"))}

    def events(meas):                                            # anchors only; grace notes are case relations
        return [e for e in meas.iter() if e.tag in (q("note"), q("rest")) and e not in in_grace]

    measures = list(root.iter(q("measure")))
    start = BARS_BACK.get(measures[0].get("left")) if measures else None
    end = None
    for k, meas in enumerate(measures):
        group = events(meas)
        for e in group:
            anchors.append(read_anchor(e, tonic, zones))
        right = BARS_BACK.get(meas.get("right"))
        if k + 1 < len(measures):
            boundaries.append(Boundary(group[-1].get(XML_ID), events(measures[k + 1])[0].get(XML_ID), right))
        else:
            end = right
    owner = {c.get(XML_ID): e.get(XML_ID) for e in root.iter(q("note")) for c in e.findall(q("artic"))}
    marks, texts = [], []
    for e in root.iter():
        tag = e.tag.split("}")[1]
        if tag == "annot" and any(t.startswith("jp.text.") for t in (e.get("type") or "").split()):
            texts.append(e)                                       # annotation text, read after the owners
            continue
        if tag == "choice":
            alts = [next(iter(u)) for u in e.findall(q("unclear"))]
            cands = [read_mark(a, owner) for a in alts]
            relations.append({"id": e.get(XML_ID), "kind": "attachment", "type": cands[0].type,
                              "candidates": [m.target for m in cands], "cert": e.find(q("unclear")).get("cert")})
            continue
        if parent.get(e) is not None and parent[e].tag == q("unclear") and parent[parent[e]].tag == q("choice"):
            continue                                              # read above as a candidate
        cert = parent[e].get("cert") if parent.get(e) is not None and parent[e].tag == q("unclear") else "high"
        types = (e.get("type") or "").split()
        if tag == "graceGrp":
            relations.append(read_grace(e, parent, in_grace, cert, zones,
                                        GRACE_SIDES if meta.get("profile") == PROFILE else GRACE_SIDES_LEGACY))
            continue
        if "jp.gap.after" in types:
            jp_type = next((t[len("jp.mark."):] for t in types if t.startswith("jp.mark.")), tag)
            ref = e.get("startid") or e.get("plist")
            bar = next((t[len("jp.bar."):] for t in types if t.startswith("jp.bar.")), None)
            relations.append({"id": e.get(XML_ID), "kind": "gap", "type": jp_type, "after": ref[1:], "bar": bar,
                              "cert": cert})
        elif tag in SCOPES:
            relations.append(scope(e, tag, cert))
        elif tag == "annot" and any(t.startswith("jp.scope.") for t in types):
            relations.append(scope(e, next(t for t in types if t.startswith("jp.scope."))[len("jp.scope."):], cert))
        elif tag in ("artic", "mordent", "annot", *CONTROL.values()):
            m = read_mark(e, owner)
            if m is not None:
                marks.append(m)
    w = WScore(score_id=score_id, side=meta.get("side"), anchors=anchors, boundaries=boundaries, marks=marks,
               start_barline=start, end_barline=end, tonic=tonic_text, meter=meter,
               **{k: meta.get(k) for k in OPAQUE if k != "side"})
    header = read_texts(texts, anchors, marks, relations, warn)
    if relations:
        warn.append(f"{len(relations)} relation(s) have no W field; returned in the case record only")
    case = None
    if relations or header is not None:
        case = {"schema": CASE_SCHEMA, "score_id": score_id, "relations": relations}
        if header is not None:
            case["header_text"] = header
    return w, case, warn


def read_texts(texts, anchors, marks, relations, warn):
    """Put each jp.text.* annot back on its owner (anchor/mark note, relation basis). Returns the header text or
    None. Text whose owner is not in the file, or a second text for the same owner and kind, is not dropped
    silently: the reader warns with the text."""
    by_id = {**{a.id: ("anchor", a) for a in anchors}, **{m.id: ("mark", m) for m in marks},
             **{r["id"]: ("relation", r) for r in relations}}
    header, seen = None, set()
    for e in texts:
        types = (e.get("type") or "").split()
        kind = next(t for t in types if t.startswith("jp.text."))
        s = "".join(e.itertext())
        ref = (e.get("plist") or "").split()
        target = ref[0][1:] if len(ref) == 1 and ref[0].startswith("#") else None
        if (kind, target) in seen:
            warn.append(f"second {kind} annotation for {target!r} not read: {s!r}")
            continue
        seen.add((kind, target))
        what, obj = by_id.get(target, (None, None))
        if kind == TEXT_HEADER and not ref:
            header = s
        elif kind == TEXT_NOTE and what in ("anchor", "mark"):
            obj.note = s
        elif kind == TEXT_BASIS and what == "relation":
            obj["basis"] = s
        else:
            warn.append(f"{kind} annotation for unknown owner {e.get('plist')!r} not read: {s!r}")
    return header


def read_grace(g, parent, in_grace, cert, zones, sides=GRACE_SIDES):
    """Case relation of kind grace from a graceGrp: the target is the nearest anchor after (grace notes printed
    before it) or before (printed after it) the group in the layer. `sides` is the side -> @attach map of the
    file's profile version."""
    side = {v: k for k, v in sides.items()}[g.get("attach")]
    box = parent[g] if parent[g].tag == q("unclear") else g
    sibs = [c for c in parent[box] if c is box or c.tag in (q("note"), q("rest"))]
    k = sibs.index(box)
    target = next(iter(sibs[k + 1:] if side == "before" else reversed(sibs[:k])))
    notes = []
    for n in g.findall(q("note")):
        toks = dict(t[len("jp."):].split(".", 1) for t in n.get("type", "").split() if t.startswith("jp."))
        d = {"id": n.get(XML_ID), "digit": None if toks.get("digit") == "null" else int(n.get("deg"))}
        for f in GRACE_KEYS[1:]:
            v = toks.get(TOKEN_KEY[f])
            d[f] = None if v in (None, "null") else (v if f == "accidental" else int(v))
        facs = n.get("facs")
        d["bbox"] = zones.get(facs[1:]) if facs else None
        notes.append(d)
    typ = next((t[len("jp.mark."):] for t in (g.get("type") or "").split() if t.startswith("jp.mark.")), "grace")
    return {"id": g.get(XML_ID), "kind": "grace", "type": typ, "target": target.get(XML_ID), "side": side,
            "notes": notes, "cert": cert}


def scope(e, typ, cert):
    return {"id": e.get(XML_ID), "kind": "scope", "type": typ, "start": e.get("startid")[1:],
            "end": e.get("endid")[1:], "cert": cert}


def read_mark(e, owner):
    """W Mark from an element written by attach() or a target-unknown annot; None for anything else."""
    tag, mid = e.tag.split("}")[1], e.get(XML_ID)
    types = (e.get("type") or "").split()
    jp_type = next((t[len("jp.mark."):] for t in types if t.startswith("jp.mark.")), None)
    if tag == "artic":
        return Mark(mid, ARTIC_BACK[e.get("artic")], owner[mid])
    if tag in CONTROL.values():
        return Mark(mid, tag, e.get("startid")[1:])
    if tag == "mordent" and jp_type:
        return Mark(mid, jp_type, e.get("startid")[1:])
    if tag == "annot" and "jp.target.unknown" in types:
        return Mark(mid, jp_type, None)
    if tag == "annot" and "jp.target.single" in types:
        return Mark(mid, jp_type, e.get("plist")[1:])
    return None


def read_anchor(e, tonic, zones):
    kind = e.tag.split("}")[1]
    toks = dict(t[len("jp."):].split(".", 1) for t in e.get("type", "").split() if t.startswith("jp."))
    fields = {}
    for key, f in FIELD_OF_KEY.items():
        v = toks.get(key)
        fields[f] = None if v in (None, "null") else (v if f == "accidental" else int(v))
    if kind == "note":
        digit = int(e.get("deg")) if e.get("deg") else None
    else:
        digit = None if toks.get("digit") == "null" else 0
    rel = None
    if e.get("pname") is not None and tonic is not None:
        rel = unspell(tonic, e.get("pname"), e.get("oct"), e.get("accid.ges"))
    dur = None
    if e.get("dur") is not None:
        d = int(e.get("dots", 0))
        dur = DUR_BACK[e.get("dur")] * (2 - Fraction(1, 2 ** d))
    facs = e.get("facs")
    return Anchor(id=e.get(XML_ID), kind=kind, digit=digit, rel=rel, dur=dur,
                  bbox=zones.get(facs[1:]) if facs else None, **fields)
