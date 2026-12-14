"""Hand-checked tests for the MEI reference profile jp-mei/0.1 (docs/mei_profile.md).

Expected pitches and durations below were worked out by hand from the profile's conventions (un-dotted 1 = tonic
in octave 4; @dur/@dots = Western value of the derived duration), not copied from the code's output.
Run: python tests/test_mei.py (or pytest). Schema validation tests need xmllint and schema/mei-all.rng.
"""

import re
import sys
import tempfile
import xml.etree.ElementTree as ET
from fractions import Fraction as F
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "src" / "mei"))
from jianpu_eval.jner.fixtures import make  # noqa: E402
from jianpu_eval.jner.mei import NS, PROFILE, XML_ID, from_mei, to_mei  # noqa: E402
from jianpu_eval.jner.model import Mark  # noqa: E402

HAVE_SCHEMA = (ROOT / "schema" / "mei-all.rng").exists()


def w_of(text, tonic="C", meter=None, **kw):
    w = make(text, **kw)
    w.tonic, w.meter = tonic, meter
    return w


def el(mei_text, xml_id):
    root = ET.fromstring(mei_text.encode("utf-8"))
    return next(e for e in root.iter() if e.get(XML_ID) == xml_id)


def same(w, back):
    assert [a.__dict__ | {"src": ""} for a in w.anchors] == [a.__dict__ for a in back.anchors]
    assert [(b.left, b.right, b.type) for b in w.boundaries] == [(b.left, b.right, b.type) for b in back.boundaries]
    assert sorted((m.id, m.type, m.target) for m in w.marks) == sorted((m.id, m.type, m.target) for m in back.marks)
    assert (w.tonic, w.meter, w.start_barline, w.end_barline) == (back.tonic, back.meter, back.start_barline,
                                                                    back.end_barline)


# ---------------------------------------------------------------- written units vs derived pitch

def test_spec_note_and_rest():
    # 1=C: 5 with one upper dot and one underline = G5, a quaver; rest 0 = crotchet
    w = w_of("5'_ 0")
    text, _ = to_mei(w)
    n, r = el(text, "a1"), el(text, "a2")
    assert (n.get("deg"), n.get("pname"), n.get("oct"), n.get("accid.ges"), n.get("dur")) == ("5", "g", "5", "n", "8")
    assert n.get("type").split() == ["jp.up.1", "jp.down.0", "jp.acc.none", "jp.ul.1", "jp.aug.0", "jp.dash.0"]
    assert r.tag == f"{{{NS}}}rest" and r.get("dur") == "4" and r.get("deg") is None
    same(w, from_mei(text)[0])


def test_printed_flat_is_not_western_flat():
    # 1=D: degree 7 is C#; a printed flat lowers the degree to C natural. MEI written @accid would say Cb (the
    # dolce export bug, decisions.md D5), so the profile never writes @accid on notes.
    w = w_of("b7 | 7", tonic="D")
    text, _ = to_mei(w)
    flat7, plain7 = el(text, "a1"), el(text, "a2")
    assert (flat7.get("pname"), flat7.get("oct"), flat7.get("accid.ges"), flat7.get("accid")) == ("c", "5", "n", None)
    assert "jp.acc.flat" in flat7.get("type").split()
    assert (plain7.get("pname"), plain7.get("accid.ges")) == ("c", "s")
    assert "jp.acc.none" in plain7.get("type").split()
    same(w, from_mei(text)[0])


def test_low_octave_and_flat_tonic():
    # 1=Bb: 6 with one lower dot = G4 (Bb4 - 3 semitones); #4 = E natural (degree 4 of Bb is Eb)
    w = w_of("6, #4", tonic="Bb")
    text, _ = to_mei(w)
    assert (el(text, "a1").get("pname"), el(text, "a1").get("oct"), el(text, "a1").get("accid.ges")) == ("g", "4", "n")
    assert (el(text, "a2").get("pname"), el(text, "a2").get("oct"), el(text, "a2").get("accid.ges")) == ("e", "5", "n")
    same(w, from_mei(text)[0])


def test_dashes_are_not_western_dots():
    # 5 - - is three crotchets: Western dotted half (@dur 2, @dots 1), but no jianpu augmentation dot
    w = w_of("5--")
    n = el(to_mei(w)[0], "a1")
    assert (n.get("dur"), n.get("dots")) == ("2", "1")
    assert {"jp.aug.0", "jp.dash.2"} <= set(n.get("type").split())
    # 5. is a crotchet and a half: @dur 4 @dots 1, and one jianpu augmentation dot
    n = el(to_mei(w_of("5."))[0], "a1")
    assert (n.get("dur"), n.get("dots")) == ("4", "1") and "jp.aug.1" in n.get("type").split()


def test_unknown_written_field_stays_unknown():
    w = w_of("3_ 2")
    w.anchors[0].underline = None
    w.anchors[1].rel = None
    text, _ = to_mei(w)
    assert "jp.ul.null" in el(text, "a1").get("type").split()
    assert el(text, "a2").get("pname") is None
    back = from_mei(text)[0]
    assert back.anchors[0].underline is None and back.anchors[1].rel is None
    same(w, back)


def test_inexpressible_values_are_reported_not_invented():
    w = w_of("1 2", tonic=None)
    w.anchors[1].dur = F(5)                                       # five crotchets: no single Western value
    text, warn = to_mei(w)
    assert el(text, "a1").get("pname") is None and el(text, "a2").get("dur") is None
    assert any("a1: rel" in x for x in warn) and any("a2: dur 5" in x for x in warn)
    back = from_mei(text)[0]
    assert back.anchors[0].rel is None and back.anchors[1].dur is None


# ---------------------------------------------------------------- bar lines and marks

def test_barlines():
    w = w_of("|| 1 | 2 || 3 |.")
    text, _ = to_mei(w)
    back = from_mei(text)[0]
    assert (back.start_barline, back.end_barline) == ("||", "|.")
    assert [(b.left, b.right, b.type) for b in back.boundaries] == [("a1", "a2", "|"), ("a2", "a3", "||")]
    w.boundaries[0].type = None                                   # position known, type unknown
    back = from_mei(to_mei(w)[0])[0]
    assert back.boundaries[0].type is None and back.boundaries[1].type == "||"


def test_marks_each_kind():
    w = w_of("1{staccato} 2{trill} 3{fermata} 4{prall} 5{accent} 6{叠音}")
    w.marks.append(Mark("m7", "trill", None))
    text, _ = to_mei(w)
    assert el(text, "m1").tag == f"{{{NS}}}artic" and el(text, "m1").get("artic") == "stacc"
    assert el(text, "m2").tag == f"{{{NS}}}trill" and el(text, "m2").get("startid") == "#a2"
    assert el(text, "m4").tag == f"{{{NS}}}mordent" and el(text, "m4").get("type") == "jp.mark.prall"
    assert el(text, "m6").tag == f"{{{NS}}}annot" and el(text, "m6").get("plist") == "#a6"
    assert el(text, "m6").get("type").split() == ["jp.mark.叠音", "jp.target.single"]   # original term, CJK is NMTOKEN
    assert el(text, "m7").get("type").split() == ["jp.mark.trill", "jp.target.unknown"]
    same(w, from_mei(text)[0])


def test_case_relations_live_outside_w():
    w = w_of("1 2 3 4")
    case = {"schema": "jner-case-rel/0.1", "score_id": "fx", "relations": [
        {"id": "s1", "kind": "scope", "type": "slur", "start": "a1", "end": "a3", "cert": "high"},
        {"id": "s2", "kind": "scope", "type": "slur", "start": "a2", "end": "a4", "cert": "medium"},
        {"id": "u1", "kind": "attachment", "type": "fermata", "candidates": ["a3", "a4"], "cert": "low"}]}
    text, _ = to_mei(w, case)
    assert el(text, "s1").get("endid") == "#a3"
    back, case_back, warn = from_mei(text)
    assert back.marks == [] and case_back["relations"] == case["relations"]
    assert any("no W field" in x for x in warn)


def test_breath_and_tie_are_native():
    # breath sits on the note it follows; a tie is a scope like a slur
    w = w_of("5 5{breath} | 6")
    case = {"relations": [{"id": "t1", "kind": "scope", "type": "tie", "start": "a1", "end": "a2", "cert": "high"}]}
    text, _ = to_mei(w, case)
    assert el(text, "m1").tag == f"{{{NS}}}breath" and el(text, "m1").get("startid") == "#a2"
    assert el(text, "t1").tag == f"{{{NS}}}tie" and el(text, "t1").get("endid") == "#a2"
    back, case_back, _ = from_mei(text)
    same(w, back)
    assert case_back["relations"] == case["relations"]


def test_gap_marks_are_not_attached_to_a_note():
    # breath marks printed in the gap after a note: inside a bar, and before / after a bar line
    w = w_of("6- 5 | 3 5 | 1 |.")
    case = {"relations": [
        {"id": "b1", "kind": "gap", "type": "breath", "after": "a1", "bar": None, "cert": "high"},
        {"id": "b2", "kind": "gap", "type": "breath", "after": "a2", "bar": "before", "cert": "high"},
        {"id": "b3", "kind": "gap", "type": "breath", "after": "a5", "bar": "before", "cert": "medium"},
        {"id": "g1", "kind": "gap", "type": "caesura", "after": "a4", "bar": "after", "cert": "high"}]}
    text, _ = to_mei(w, case)
    b2 = el(text, "b2")
    assert b2.tag == f"{{{NS}}}breath" and b2.get("startid") == "#a2"
    assert b2.get("type").split() == ["jp.gap.after", "jp.bar.before"]
    assert el(text, "g1").tag == f"{{{NS}}}annot" and "jp.gap.after" in el(text, "g1").get("type").split()
    back, case_back, _ = from_mei(text)
    assert back.marks == []                                       # not W marks: no note owns them
    by_id = lambda rs: sorted(rs, key=lambda r: r["id"])          # read back in document order
    assert by_id(case_back["relations"]) == by_id(case["relations"])


def test_case_record_is_checked():
    from jianpu_eval.jner.mei import validate_case
    w = w_of("1 2 | 3")
    assert validate_case({"relations": [{"id": "b1", "kind": "gap", "type": "breath", "after": "a2"}]}, w)  # bar?
    bad = [{"id": "s1", "kind": "scope", "type": "slur", "start": "a3", "end": "a1"},           # backwards
           {"id": "s2", "kind": "scope", "type": "slur", "start": "a1", "end": "a9"},           # unknown anchor
           {"id": "u1", "kind": "attachment", "type": "trill", "candidates": ["a1"]},           # one candidate
           {"id": "a2", "kind": "scope", "type": "slur", "start": "a1", "end": "a2"},           # id taken
           {"id": "s3", "kind": "scope", "type": "two words", "start": "a1", "end": "a2"},
           {"id": "s4", "kind": "scope", "type": "slur", "start": "a1", "end": "a2", "cert": "sure"},
           {"id": "b1", "kind": "gap", "type": "breath", "after": "a1", "bar": "before"},       # no bar in that gap
           {"id": "b2", "kind": "gap", "type": "breath", "after": "a9"}]
    for r in bad:
        assert validate_case({"relations": [r]}, w), r
    assert validate_case({"relations": [{"id": "s1", "kind": "scope", "type": "slur", "start": "a1", "end": "a3"}]},
                         w) == []
    try:
        to_mei(w, {"relations": [bad[0]]})
    except ValueError:
        return
    raise AssertionError("bad case record written")


def test_ids_must_not_collide():
    w = w_of("1 2")
    w.marks.append(Mark("a1", "trill", "a2"))
    try:
        to_mei(w)
    except ValueError:
        return
    raise AssertionError("colliding ids accepted")


# ---------------------------------------------------------------- schema validity

def test_outputs_validate():
    if not HAVE_SCHEMA:
        print("skip: schema/mei-all.rng missing")
        return
    from validate import validate
    w = w_of("|| 1{staccato} 2'_{trill} 3,_{breath} | b4--{fermata} 5.{prall} 6{叠音} 0 |.", tonic="Eb", meter="4/4")
    w.anchors[0].bbox = [10.5, 20.0, 30.2, 44.9]
    w.marks.append(Mark("m9", "tenuto", None))
    case = {"relations": [{"id": "s1", "kind": "scope", "type": "slur", "start": "a1", "end": "a3", "cert": "low"},
                          {"id": "t1", "kind": "scope", "type": "tie", "start": "a3", "end": "a4", "cert": "high"},
                          {"id": "b1", "kind": "gap", "type": "breath", "after": "a3", "bar": "before", "cert": "low"},
                          {"id": "b2", "kind": "gap", "type": "breath", "after": "a1", "bar": None, "cert": "high"},
                          {"id": "u1", "kind": "attachment", "type": "trill", "candidates": ["a4", "a5"],
                           "cert": "medium"}]}
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / "t.mei"
        p.write_text(to_mei(w, case)[0], encoding="utf-8")
        res = validate(p)
    assert res == {"rng": [], "sch_subset": []}, res


if __name__ == "__main__":
    fails = 0
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            try:
                fn()
                print("ok  ", name)
            except Exception as e:  # noqa: BLE001
                fails += 1
                print("FAIL", name, type(e).__name__, e)
    sys.exit(1 if fails else 0)


def test_dizi_legend_types_validate_and_round_trip(tmp_path):
    # every type in docs/dizi_marks.json: the profile's MEI passes RNG + Schematron subset and reads back the same
    from jianpu_eval.jner.legend import RECORD_AS, load_legend, mei_of
    if HAVE_SCHEMA:
        from validate import validate
    legend = load_legend()
    types = [t for r in legend["rows"] for t in r["types"]]
    assert len({t["type"] for t in types}) == len(types)
    for t in types:
        assert t["record_as"] in RECORD_AS and " " not in t["type"]
        frag, ok, text = mei_of(t["type"], t["record_as"])
        assert ok, t["type"]
        if HAVE_SCHEMA:
            path = tmp_path / "x.mei"
            path.write_text(text, encoding="utf-8")
            v = validate(path)
            assert not v["rng"] and not v["sch_subset"], (t["type"], v)


def grace_note(nid, digit, **kw):
    return {"id": nid, "digit": digit, "octave_up": 0, "octave_down": 0, "accidental": "none", "underline": 0,
            "bbox": None, **kw}


def test_grace_notes_are_case_relations_and_native_gracegrp():
    # grace notes are not anchors: W keeps its anchors, MEI writes <graceGrp> next to the main note
    w = w_of("5 6 | 1' 2")
    case = {"relations": [
        {"id": "g1", "kind": "grace", "type": "复倚音", "target": "a2", "side": "before", "cert": "high",
         "notes": [grace_note("n1", 1, octave_up=1, underline=2, bbox=[1, 2, 3, 4]), grace_note("n2", 2, accidental="sharp")]},
        {"id": "g2", "kind": "grace", "type": "单倚音", "target": "a3", "side": "before", "cert": "low",
         "notes": [grace_note("n3", None, accidental=None)]},
        {"id": "g3", "kind": "grace", "type": "单倚音", "target": "a4", "side": "after", "cert": "high",
         "notes": [grace_note("n4", 5, underline=1)]}]}
    text, _ = to_mei(w, case)
    g1 = el(text, "g1")
    # MEI 5.1 @attach names the event the group belongs to: before-grace -> "post", after-grace -> "pre" (D40;
    # jp-mei/0.1 and 0.2 wrote them the other way round)
    assert g1.tag == f"{{{NS}}}graceGrp" and g1.get("attach") == "post" and g1.get("grace") == "unknown"
    assert el(text, "g3").get("attach") == "pre"
    back, case_back, _ = from_mei(text)
    same(w, back)                                                 # grace notes did not become anchors
    assert sorted(case_back["relations"], key=lambda r: r["id"]) == case["relations"]
    if HAVE_SCHEMA:
        from validate import validate
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "g.mei"
            p.write_text(text, encoding="utf-8")
            res = validate(p)
            assert not res["rng"] and not res["sch_subset"], res


def test_grace_relation_checks():
    from jianpu_eval.jner.mei import validate_case
    w = w_of("5 0 6")
    ok = {"id": "g1", "kind": "grace", "type": "单倚音", "target": "a3", "side": "before", "notes": [grace_note("n1", 3)]}
    assert validate_case({"relations": [ok]}, w) == []
    for bad in ({"target": "a2"}, {"target": "zz"}, {"side": "up"}, {"notes": []},
                {"notes": [grace_note("a1", 3)]}, {"notes": [grace_note("n1", 0)]}, {"notes": [grace_note("n1", 3, dashes=1)]}):
        assert validate_case({"relations": [{**ok, **bad}]}, w), bad


def test_gap_mark_after_after_grace_notes():
    # madi p0083: 5 - - - with an after-grace 1' and a breath printed after the grace note, before the bar line
    from jianpu_eval.jner.mei import validate_case
    w = w_of("5--- | 2")
    grace = {"id": "g1", "kind": "grace", "type": "单倚音", "target": "a1", "side": "after", "cert": "high",
             "notes": [grace_note("n1", 1, octave_up=1, underline=1)]}
    breath = {"id": "b1", "kind": "gap", "type": "breath", "after": "n1", "bar": "before", "cert": "high"}
    case = {"relations": [grace, breath]}
    assert validate_case(case, w) == []
    assert validate_case({"relations": [grace, {**breath, "bar": None}]}, w)        # that gap has a bar line
    pre = {**grace, "side": "before", "target": "a2"}
    assert validate_case({"relations": [pre, breath]}, w)                           # not after a before-grace
    two = {**grace, "type": "复倚音", "notes": [grace_note("n1", 1), grace_note("n2", 2)]}
    assert validate_case({"relations": [two, breath]}, w)                           # not between grace notes
    assert validate_case({"relations": [two, {**breath, "after": "n2"}]}, w) == []
    text, _ = to_mei(w, case)
    assert el(text, "b1").get("startid") == "#n1"
    back, case_back, _ = from_mei(text)
    same(w, back)
    assert sorted(case_back["relations"], key=lambda r: r["id"]) == [breath, grace]
    if HAVE_SCHEMA:
        from validate import validate
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "b.mei"
            p.write_text(text, encoding="utf-8")
            res = validate(p)
            assert not res["rng"] and not res["sch_subset"], res


def test_slide_from_a_grace_note_is_a_scope():
    # madi p0178: a small 7 printed before 1' with a slide stroke = a scope from the grace note to its main note
    from jianpu_eval.jner.mei import validate_case
    w = w_of("1' 6")
    grace = {"id": "g1", "kind": "grace", "type": "单倚音", "target": "a1", "side": "before", "cert": "high",
             "notes": [grace_note("n1", 7, underline=1)]}
    slide = {"id": "s1", "kind": "scope", "type": "上滑音", "start": "n1", "end": "a1", "cert": "high"}
    down = {"id": "s2", "kind": "scope", "type": "下滑音", "start": "a1", "end": "a2", "cert": "high"}
    case = {"relations": [grace, slide, down]}
    assert validate_case(case, w) == []
    assert validate_case({"relations": [grace, {**slide, "start": "a1", "end": "n1"}]}, w)   # end before start
    text, _ = to_mei(w, case)
    assert el(text, "s1").get("startid") == "#n1" and el(text, "s1").get("endid") == "#a1"
    back, case_back, _ = from_mei(text)
    same(w, back)
    assert sorted(case_back["relations"], key=lambda r: r["id"]) == [grace, slide, down]
    if HAVE_SCHEMA:
        from validate import validate
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "s.mei"
            p.write_text(text, encoding="utf-8")
            res = validate(p)
            assert not res["rng"] and not res["sch_subset"], res


# ---------------------------------------------------------------- jp-mei/0.2: annotation text (N3, 2026-12-03)

HAVE_FULL = HAVE_SCHEMA and (ROOT / "tools" / "saxon-he-9.9.1-8.jar").exists() and \
    (ROOT / "tools" / "schxslt-1.10.1.jar").exists()


def texts_of(mei_text):
    """[(type, plist, text)] of the jp.text.* annots, which must all sit in fileDesc/notesStmt."""
    root = ET.fromstring(mei_text.encode("utf-8"))
    stmt = root.find(f".//{{{NS}}}fileDesc/{{{NS}}}notesStmt")
    in_stmt = set(stmt) if stmt is not None else set()
    out = []
    for e in root.iter(f"{{{NS}}}annot"):
        if (e.get("type") or "").startswith("jp.text."):
            assert e in in_stmt, "text annot outside notesStmt"
            assert e.get(XML_ID) is None                          # no new ids: nothing can collide
            out.append((e.get("type"), e.get("plist"), e.text))
    return out


def rich_fixture():
    """Hand-authored: every text kind, every relation kind with cert other than high, a mark with unknown target."""
    w = w_of("1{trill} 2{叠音} | 3 4 | 5- 6 |.", meter="2/4")
    w.anchors[0].note = "气震音在小节后两拍"                       # Chinese (as madi p0134)
    w.anchors[2].note = 'a < b & c > d "q" \'s\''                 # XML special characters
    w.anchors[3].note = "line one\nline two\t(tab)"               # multi-line
    w.anchors[4].note = "  leading and trailing spaces  "
    w.marks[0].note = "review tool"
    w.marks.append(Mark("m9", "fermata", None, note="seen, target unknown"))
    case = {"schema": "jner-case-rel/0.1", "score_id": w.score_id, "header_text": "1=C（C调曲笛 筒音作5）", "relations": [
        {"id": "s1", "kind": "scope", "type": "slur", "start": "a1", "end": "a2", "cert": "medium",
         "basis": "arc ends between a2 and a3; read as a2"},
        {"id": "s2", "kind": "scope", "type": "上滑音", "start": "a3", "end": "a4", "cert": "high", "basis": "印刷清楚"},
        {"id": "b1", "kind": "gap", "type": "breath", "after": "a2", "bar": "before", "cert": "low",
         "basis": "∨ could also be an accent"},
        {"id": "g1", "kind": "grace", "type": "单倚音", "target": "a6", "side": "before", "cert": "low",
         "notes": [grace_note("n1", 7, underline=1)], "basis": "small digit, maybe a fingering number"},
        {"id": "u1", "kind": "attachment", "type": "打音", "candidates": ["a4", "a5"], "cert": "low",
         "basis": "symbol printed between the two notes"}]}
    return w, case


def test_annotation_text_round_trips():
    w, case = rich_fixture()
    text, warn = to_mei(w, case)
    t = texts_of(text)
    assert ("jp.text.note", "#a1", "气震音在小节后两拍") in t and ("jp.text.note", "#m9", "seen, target unknown") in t
    assert ("jp.text.basis", "#u1", "symbol printed between the two notes") in t        # owner: the <choice>
    assert ("jp.text.header", None, "1=C（C调曲笛 筒音作5）") in t
    assert len(t) == 4 + 2 + 5 + 1                                 # anchor notes, mark notes, bases, header
    assert not [x for x in warn if "not carried" in x and "src text" not in x], warn   # src: declared loss
    back, case_back, _ = from_mei(text)
    same(w, back)
    assert {m.id: m.note for m in back.marks} == {m.id: m.note for m in w.marks}   # order: header marks first
    by_id = lambda rs: sorted(rs, key=lambda r: r["id"])
    assert by_id(case_back["relations"]) == by_id(case["relations"])                  # basis and cert included
    assert case_back["header_text"] == case["header_text"]


def test_empty_text_writes_nothing():
    w = w_of("1{trill} 2")
    w.anchors[0].note = ""
    case = {"header_text": "", "relations": [{"id": "s1", "kind": "scope", "type": "slur", "start": "a1",
                                              "end": "a2", "cert": "high", "basis": ""}]}
    text, _ = to_mei(w, case)
    assert texts_of(text) == []
    back, case_back, _ = from_mei(text)
    assert back.anchors[0].note == "" and "basis" not in case_back["relations"][0]
    assert "header_text" not in case_back
    # no relation, no text: no case record at all (as in 0.1)
    assert from_mei(to_mei(w_of("1 2"), {"header_text": "", "relations": []})[0])[1] is None


def test_several_texts_around_one_anchor():
    # a1 has its own note, two marks on it with notes, a scope starting on it and a candidate set including it:
    # every text must come back on its own owner, not on a1
    w = w_of("1{trill}{accent} 2 3")
    w.anchors[0].note = "anchor text"
    w.marks[0].note, w.marks[1].note = "trill text", "accent text"
    case = {"relations": [
        {"id": "s1", "kind": "scope", "type": "slur", "start": "a1", "end": "a3", "cert": "high", "basis": "scope text"},
        {"id": "u1", "kind": "attachment", "type": "fermata", "candidates": ["a1", "a2"], "cert": "medium",
         "basis": "candidate text"}]}
    text, _ = to_mei(w, case)
    assert el(text, "m2").tag == f"{{{NS}}}artic"                  # the accent text's owner is inside a1
    back, case_back, warn = from_mei(text)
    assert back.anchors[0].note == "anchor text" and [a.note for a in back.anchors[1:]] == ["", ""]
    assert {m.id: m.note for m in back.marks} == {"m1": "trill text", "m2": "accent text"}
    assert {r["id"]: r["basis"] for r in case_back["relations"]} == {"s1": "scope text", "u1": "candidate text"}
    assert not [x for x in warn if "annotation" in x]


def test_text_for_an_unknown_owner_is_reported_not_dropped():
    w = w_of("1 2")
    w.anchors[0].note = "kept"
    text, _ = to_mei(w)
    extra = ('<annot type="jp.text.note" plist="#zz">orphan &amp; text</annot>'
             '<annot type="jp.text.note" plist="#a1">second</annot>')
    text = text.replace('plist="#a1">kept</annot>', 'plist="#a1">kept</annot>' + extra)
    back, _, warn = from_mei(text)
    assert back.anchors[0].note == "kept"                          # the first text of an owner wins
    assert any("unknown owner" in x and "orphan & text" in x for x in warn)
    assert any("second jp.text.note" in x and "second" in x for x in warn)


def test_text_xml_cannot_hold_is_refused_with_a_warning():
    w = w_of("1 2")
    w.anchors[0].note = "windows\r\nline end"
    w.anchors[1].note = "bell\x07"
    text, warn = to_mei(w)
    assert texts_of(text) == []
    assert any("a1: jp.text.note: carriage return" in x for x in warn)
    assert any("a2: jp.text.note: character U+0007" in x for x in warn)


def test_reads_profile_0_1_files():
    w = w_of("1{trill} 2")
    text, _ = to_mei(w)
    old = text.replace(f'"profile": "{PROFILE}"', '"profile": "jp-mei/0.1"')
    assert old != text
    same(w, from_mei(old)[0])
    try:
        from_mei(text.replace(f'"profile": "{PROFILE}"', '"profile": "jp-mei/9"'))
    except ValueError:
        return
    raise AssertionError("unknown profile accepted")


def test_full_schematron_on_new_text_and_uncertainty_fixture():
    if not HAVE_FULL:
        print("skip: full Schematron toolchain missing (tools)")
        return
    from validate import validate_files
    w, case = rich_fixture()
    text, _ = to_mei(w, case)
    with tempfile.TemporaryDirectory() as d:
        good, bad = Path(d) / "good.mei", Path(d) / "bad.mei"
        good.write_text(text, encoding="utf-8")
        bad.write_text(text.replace('plist="#u1"', 'plist="#nowhere"'), encoding="utf-8")
        res = validate_files([good, bad], full=True)
    assert res[str(good)] == {"rng": [], "sch_subset": [], "sch_full": []}, res[str(good)]
    assert res[str(bad)]["sch_full"] and res[str(bad)]["sch_subset"]    # dangling @plist: MEI warning, subset error


# ---------------------------------------------------------------- jp-mei/0.3: graceGrp/@attach direction (D40, 2026-12-11)
# MEI 5.1 att.graceGrp.log/@attach: "pre" = attached to the preceding event (Nachschlag), "post" = attached to the
# following event. jp-mei/0.1 and 0.2 wrote before-grace groups as "pre" and after-grace groups as "post".

def layer_neighbours(mei_text, xml_id):
    """(previous, next) note/rest ids next to the element xml_id (or its unclear wrapper) in its layer."""
    root = ET.fromstring(mei_text.encode("utf-8"))
    parent = {c: p for p in root.iter() for c in p}
    e = next(x for x in root.iter() if x.get(XML_ID) == xml_id)
    box = parent[e] if parent[e].tag == f"{{{NS}}}unclear" else e
    sibs = list(parent[box])
    k = sibs.index(box)
    event = lambda xs: next((x.get(XML_ID) for x in xs if x.tag in (f"{{{NS}}}note", f"{{{NS}}}rest")), None)
    return event(reversed(sibs[:k])), event(sibs[k + 1:])


def legacy(text, version):
    """The same encoding as jp-mei/0.1 or 0.2 wrote it: the old profile name and the two @attach values swapped."""
    swap = {"pre": "post", "post": "pre"}
    out = re.sub(r'(<graceGrp [^>]*attach=")(pre|post)"', lambda m: m.group(1) + swap[m.group(2)] + '"', text)
    return out.replace(PROFILE, version)


def test_before_grace_is_attached_to_the_following_event():
    # a 倚音 printed before its main note belongs to that note, which is the following event: attach="post"
    w = w_of("5 6 | 1' 2")
    case = {"relations": [
        {"id": "g1", "kind": "grace", "type": "单倚音", "target": "a2", "side": "before", "cert": "high",
         "notes": [grace_note("n1", 1, octave_up=1)]},
        {"id": "g2", "kind": "grace", "type": "复倚音", "target": "a1", "side": "before", "cert": "low",   # first
         "notes": [grace_note("n2", 3), grace_note("n3", 4)]}]}                                           # event
    text, _ = to_mei(w, case)
    for gid, target in (("g1", "a2"), ("g2", "a1")):
        assert el(text, gid).get("attach") == "post", gid
        assert layer_neighbours(text, gid)[1] == target, gid         # the following event is the main note


def test_after_grace_is_attached_to_the_preceding_event():
    # a 赠音 printed after its main note (madi p0083 g1, paper Listing 1) is a Nachschlag: attach="pre"
    w = w_of("5--- | 2 3")
    case = {"relations": [
        {"id": "g1", "kind": "grace", "type": "单倚音", "target": "a1", "side": "after", "cert": "high",
         "notes": [grace_note("n1", 1, octave_up=1, underline=1)]},
        {"id": "g2", "kind": "grace", "type": "单倚音", "target": "a3", "side": "after", "cert": "medium",  # last
         "notes": [grace_note("n2", 5)]}]}                                                                 # event
    text, _ = to_mei(w, case)
    for gid, target in (("g1", "a1"), ("g2", "a3")):
        assert el(text, gid).get("attach") == "pre", gid
        assert layer_neighbours(text, gid)[0] == target, gid         # the preceding event is the main note


def test_reads_0_2_files_with_their_own_attach_map():
    # files labelled jp-mei/0.1 or 0.2 (before-grace written "pre") still read back as side "before"
    w = w_of("5 6 | 1' 2")
    case = {"relations": [
        {"id": "g1", "kind": "grace", "type": "单倚音", "target": "a2", "side": "before", "cert": "high",
         "notes": [grace_note("n1", 1, octave_up=1)]},
        {"id": "g2", "kind": "grace", "type": "单倚音", "target": "a4", "side": "after", "cert": "high",
         "notes": [grace_note("n2", 5, underline=1)]}]}
    text, _ = to_mei(w, case)
    for version in ("jp-mei/0.2", "jp-mei/0.1"):
        old = legacy(text, version)
        assert el(old, "g1").get("attach") == "pre" and el(old, "g2").get("attach") == "post"
        assert f'"profile": "{version}"' in old and PROFILE not in old
        back, case_back, _ = from_mei(old)
        same(w, back)
        assert sorted(case_back["relations"], key=lambda r: r["id"]) == case["relations"], version
    # the map is chosen by the file's label: the old value under the 0.3 label reads as the other side (g1 alone,
    # which has a note on each side; g2 would point past the end of the layer)
    one, _ = to_mei(w, {"relations": case["relations"][:1]})
    relabelled = legacy(one, "jp-mei/0.2").replace('"profile": "jp-mei/0.2"', f'"profile": "{PROFILE}"')
    g1 = from_mei(relabelled)[1]["relations"][0]
    assert (g1["side"], g1["target"]) == ("after", "a1")


def test_grace_round_trip_0_3():
    # before and after groups, one and several notes, every cert, first and last event of a layer, a gap mark after
    # an after-grace note and a slide from a grace note: the case record comes back unchanged and the file validates
    w = w_of("5 6 | 1' 2 | 3---")
    rels = [
        {"id": "g1", "kind": "grace", "type": "复倚音", "target": "a1", "side": "before", "cert": "high",
         "notes": [grace_note("n1", 3, underline=1), grace_note("n2", 4, accidental="sharp")]},
        {"id": "g2", "kind": "grace", "type": "单倚音", "target": "a2", "side": "after", "cert": "low",
         "notes": [grace_note("n3", 1, octave_up=1, bbox=[1.5, 2, 3, 4.2])]},
        {"id": "b1", "kind": "gap", "type": "breath", "after": "n3", "bar": "before", "cert": "high"},
        {"id": "g3", "kind": "grace", "type": "单倚音", "target": "a3", "side": "before", "cert": "medium",
         "notes": [grace_note("n4", 7, underline=1)]},
        {"id": "s1", "kind": "scope", "type": "上滑音", "start": "n4", "end": "a3", "cert": "high"},
        {"id": "g4", "kind": "grace", "type": "单倚音", "target": "a5", "side": "after", "cert": "unknown",
         "notes": [grace_note("n5", 2, octave_down=1)]}]
    case = {"relations": rels}
    from jianpu_eval.jner.mei import validate_case
    assert validate_case(case, w) == []
    text, _ = to_mei(w, case)
    assert [el(text, g).get("attach") for g in ("g1", "g2", "g3", "g4")] == ["post", "pre", "post", "pre"]
    back, case_back, _ = from_mei(text)
    same(w, back)
    got = {r["id"]: r for r in case_back["relations"]}
    for r in rels:
        b = got[r["id"]]
        if r["kind"] == "grace":                 # boxes are integer zones (declared loss); everything else equal
            assert [n["bbox"] for n in b["notes"]] == [None if n["bbox"] is None else [1, 2, 3, 5] for n in r["notes"]]
            b = {**b, "notes": [{**n, "bbox": m["bbox"]} for n, m in zip(b["notes"], r["notes"])]}
        assert b == r, r["id"]
    order = [r["id"] for r in rels]
    again, _ = to_mei(back, {**case_back, "relations": sorted(case_back["relations"], key=lambda r: order.index(r["id"]))})
    assert again == text                                              # a second round writes the same file
    if HAVE_SCHEMA:
        from validate import validate, validate_files
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "g.mei"
            p.write_text(text, encoding="utf-8")
            res = validate_files([p], full=True)[str(p)] if HAVE_FULL else validate(p)
        assert not any(res.values()), res


# ---------------------------------------------------------------- profile Schematron, fourth layer (D43, 2026-12-13)

def test_writer_output_passes_profile_schematron():
    # the writer's output for the test fixtures passes the profile's own rules (scripts/mei/jp-mei-0.3.sch); a copy
    # with @deg="3+" (valid MEI 5.1, outside the profile) fails them through P3 only
    import shutil
    if not HAVE_FULL or shutil.which("java") is None:
        print("skip: Java or the Schematron jars (tools) missing")
        return
    import schematron
    from validate import profile_fixture, profile_results
    w, case = rich_fixture()
    w2 = w_of("|| 1{staccato} 2'_{trill} 3,_{breath} | b4--{fermata} 5.{prall} 6{叠音} 0 |.", tonic="Eb", meter="4/4")
    w2.marks.append(Mark("m9", "tenuto", None))
    case2 = {"relations": [{"id": "s1", "kind": "scope", "type": "slur", "start": "a1", "end": "a3", "cert": "low"},
                           {"id": "b1", "kind": "gap", "type": "breath", "after": "a3", "bar": "before", "cert": "low"},
                           {"id": "u1", "kind": "attachment", "type": "trill", "candidates": ["a4", "a5"],
                            "cert": "medium"}]}
    w3 = w_of("5 6 | 1' 2 | 3---")
    case3 = {"relations": [
        {"id": "g1", "kind": "grace", "type": "复倚音", "target": "a1", "side": "before", "cert": "high",
         "notes": [grace_note("n1", 3, underline=1), grace_note("n2", None, accidental="sharp")]},
        {"id": "g2", "kind": "grace", "type": "单倚音", "target": "a2", "side": "after", "cert": "low",
         "notes": [grace_note("n3", 1, octave_up=1, bbox=[1.5, 2, 3, 4.2])]},
        {"id": "b1", "kind": "gap", "type": "breath", "after": "n3", "bar": "before", "cert": "high"}]}
    texts = {"rich": to_mei(w, case)[0], "outputs": to_mei(w2, case2)[0], "grace": to_mei(w3, case3)[0],
             "profile_fixture": profile_fixture()}
    texts["bad"] = texts["rich"].replace('deg="3"', 'deg="3+"', 1)
    assert texts["bad"] != texts["rich"]
    with tempfile.TemporaryDirectory() as d:
        paths = {k: Path(d) / f"{k}.mei" for k in texts}
        for k, p in paths.items():
            p.write_text(texts[k], encoding="utf-8")
        res = profile_results(list(paths.values()))
        ids = schematron.validate_many([paths["bad"]], xsl=schematron.build_profile())[str(paths["bad"])]
    for k in ("rich", "outputs", "grace", "profile_fixture"):
        assert res[str(paths[k])] == [], (k, res[str(paths[k])])
    assert res[str(paths["bad"])] and ids["failed_ids"] == ["P3-deg"], ids
