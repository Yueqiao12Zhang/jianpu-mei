"""Validate MEI files against the pinned MEI 5.1 schema (docs/mei_profile.md §2).

  python src/mei/validate.py FILE.mei ...        # the three MEI layers; exit 1 if any file fails
  python src/mei/validate.py --no-full FILE ...  # rng + sch-subset only (no Java)
  python src/mei/validate.py --profile FILE ...  # add the fourth layer, sch-profile (jp-mei/0.3 files only)
  python src/mei/validate.py --self-test         # the checks must reject known-bad files (--no-full: no Java,
                                                     # so neither sch-full nor sch-profile)

Four layers (the first three check MEI 5.1, the fourth the profile):
  rng          xmllint --relaxng schema/mei-all.rng (sha256 pinned below). Grammar only: xmllint ignores
               the Schematron rules embedded in the RNG.
  sch-subset   the embedded Schematron rules whose context can match an element or attribute this profile
               writes, re-implemented here (SCH_RULES). Every element and attribute name in the file must be in
               COVERED, so a file using something the subset was not written for fails instead of passing
               unchecked. Kept as an independent second check (it needs no Java).
  sch-full     all 185 rules embedded in mei-all.rng, compiled by SchXslt 1.10.1 and run by Saxon-HE 9.9.1-8
               (src/mei/schematron.py; added 2026-12-03, N3). A failed assert of any role counts: MEI marks
               some rules (e.g. "@startid should point to an xml:id") as role="warning"; the profile requires
               none to fire. Lines are prefixed "error:" or "warning:". If the engine cannot run, the layer
               holds one line saying why, so it fails rather than passing unchecked.
  sch-profile  the profile's own rules, schema/jp-mei-0.3.sch (ISO Schematron, added 2026-12-13, D43): the
               jp.* tokens, the attributes the profile writes or never writes, the roles of annot, grace groups and
               the 0.3 label. RNG and MEI's rules accept any @type token, so the first three layers cannot see these.
               Same toolchain as sch-full (compiled once, cached by hash; one Saxon run for all files). Off unless
               asked for (profile=True / --profile): it checks jp-mei/0.3 files only, and 0.1/0.2 files fail it.

validate(path) returns {"rng", "sch_subset"} as before; validate(path, full=True) adds "sch_full";
validate(path, profile=True) adds "sch_profile". validate_files(paths, full=True, profile=False) runs Saxon once
per Schematron layer for all files.
"""

import argparse
import hashlib
import re
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RNG = ROOT / "schema" / "mei-all.rng"
RNG_URL = "https://music-encoding.org/schema/5.1/mei-all.rng"
RNG_SHA256 = "24f0d6e53eebdaf6e85f91f38fccc479bf91a200e15177d5284070cafd3b29bc"
NS = "{http://www.music-encoding.org/ns/mei}"
XML_ID = "{http://www.w3.org/XML/1998/namespace}id"

# MEI 5.1 Schematron asserts that apply to what jp-mei/0.1 writes (rule context -> test, from mei-all.rng)
SCH_RULES = [
    "trill|fermata|mordent|breath|slur|tie: @startid or @tstamp or @tstamp.ges or @tstamp.real",
    "slur|tie: @dur or @dur.ges or @endid or @tstamp2",
    "@startid/@endid/@plist: non-empty; every #ref is an xml:id in the file",
    "@facs: non-empty; every #ref is the xml:id of a surface or zone",
    "@accid.ges: not equal to ../@accid",
    "*[@dots]: @dur",
    "staffDef (not in staff): @n; @lines (or an earlier staffDef with @lines); fewer than 2 clefs",
    "staff[@n]: an earlier staffDef with that @n",
    "*[@staff]: every value is some staffDef/@n",
    "staffGrp: staff numbers unique",
    "/mei//*: no @meiversion below the root",
    "annot[@data]: inside notesStmt",
    "graceGrp (no @copyof): at least one note/rest/chord/space descendant",
    "graceGrp[@grace]: no descendant with @grace",
]
COVERED_ELEMENTS = {"mei", "meiHead", "fileDesc", "titleStmt", "title", "pubStmt", "notesStmt", "annot",
                    "encodingDesc", "projectDesc", "p", "extMeta", "music", "facsimile", "surface", "zone", "body",
                    "mdiv", "score", "scoreDef", "staffGrp", "staffDef", "keySig", "meterSig", "section",
                    "measure", "staff", "layer", "note", "rest", "artic", "trill", "fermata", "mordent", "slur",
                    "choice", "unclear", "breath", "tie", "graceGrp"}
COVERED_ATTRS = {"meiversion", XML_ID, "type", "n", "lines", "lines.visible", "pname", "accid", "count", "unit",
                 "left", "right", "deg", "oct", "accid.ges", "dur", "dots", "facs", "artic", "startid", "endid",
                 "plist", "staff", "form", "cert", "ulx", "uly", "lrx", "lry", "grace", "attach"}


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def check_rng(path):
    if sha256(RNG) != RNG_SHA256:
        return [f"schema {RNG} does not match the pinned sha256 (download {RNG_URL})"]
    r = subprocess.run(["xmllint", "--noout", "--relaxng", str(RNG), str(path)], capture_output=True, text=True)
    return [] if r.returncode == 0 else [ln for ln in r.stderr.splitlines() if ln.strip()]


def check_sch(path):
    root = ET.parse(path).getroot()
    errs = []
    els = list(root.iter())
    ids = {e.get(XML_ID) for e in els if e.get(XML_ID)}
    facs_ids = {e.get(XML_ID) for e in els if e.tag in (NS + "surface", NS + "zone") and e.get(XML_ID)}
    staff_defs = [e for e in els if e.tag == NS + "staffDef"]
    staff_ns = {e.get("n") for e in staff_defs}
    parent = {c: p for p in els for c in p}
    seen_staffdef_n = set()

    def name(e):
        return e.tag[len(NS):] if e.tag.startswith(NS) else e.tag

    def refs(e, att, pool, what):
        v = e.get(att)
        if v is None:
            return
        toks = v.split()
        if not toks:
            errs.append(f"{name(e)} @{att} empty")
        for t in toks:
            if not t.startswith("#") or t[1:] not in pool:
                errs.append(f"{name(e)} @{att}={t!r}: not {what}")

    for e in els:
        n = name(e)
        if not e.tag.startswith(NS) or n not in COVERED_ELEMENTS:
            errs.append(f"element {e.tag} is outside the checked subset")
        for a in e.attrib:
            if a not in COVERED_ATTRS:
                errs.append(f"{n} @{a} is outside the checked subset")
        if n in ("trill", "fermata", "mordent", "breath", "slur", "tie") and not any(
                e.get(a) for a in ("startid", "tstamp", "tstamp.ges", "tstamp.real")):
            errs.append(f"{n} {e.get(XML_ID)}: needs startid or tstamp")
        if n in ("slur", "tie") and not any(e.get(a) for a in ("dur", "dur.ges", "endid", "tstamp2")):
            errs.append(f"{n} {e.get(XML_ID)}: needs dur, endid or tstamp2")
        for att in ("startid", "endid", "plist"):
            refs(e, att, ids, "an xml:id in the file")
        refs(e, "facs", facs_ids, "a surface or zone")
        if e.get("accid.ges") is not None and e.get("accid.ges") == e.get("accid"):
            errs.append(f"{n} {e.get(XML_ID)}: @accid.ges equals @accid")
        if e.get("dots") is not None and e.get("dur") is None:
            errs.append(f"{n} {e.get(XML_ID)}: @dots without @dur")
        if n == "staffDef":
            if e.get("n") is None:
                errs.append("staffDef without @n")
            elif e.get("lines") is None and e.get("n") not in seen_staffdef_n:
                errs.append(f"staffDef n={e.get('n')}: no @lines")
            if len(e.findall(NS + "clef")) + len(e.findall(NS + "clefGrp")) >= 2:
                errs.append("staffDef with two clefs")
            seen_staffdef_n.add(e.get("n"))
        if n == "staff" and e.get("n") is not None and e.get("n") not in seen_staffdef_n:
            errs.append(f"staff n={e.get('n')}: no earlier staffDef")
        if e.get("staff") is not None:
            for v in e.get("staff").split():
                if v not in staff_ns:
                    errs.append(f"{n} @staff={v}: no staffDef")
        if n == "staffGrp":
            nums = [s.get("n") for s in e.iter(NS + "staffDef")]
            if len(nums) != len(set(nums)):
                errs.append("staffGrp: repeated staff number")
        if n == "graceGrp":
            if not any(name(d) in ("note", "rest", "chord", "space") for d in e.iter() if d is not e):
                errs.append(f"graceGrp {e.get(XML_ID)}: no note/rest/chord/space")
            if e.get("grace") is not None and any(d.get("grace") is not None for d in e.iter() if d is not e):
                errs.append(f"graceGrp {e.get(XML_ID)}: @grace on a descendant of a graced graceGrp")
        if e is not root and e.get("meiversion") is not None:
            errs.append(f"{n}: @meiversion below the root")
        if n == "annot" and e.get("data") is not None:
            p, inside = e, False
            while p in parent:
                p = parent[p]
                inside = inside or name(p) == "notesStmt"
            if not inside:
                errs.append("annot @data outside notesStmt")
    return errs


def full_layer(results):
    """validate_many result of one file -> list of 'error: ...' / 'warning: ...' lines."""
    return [f"error: {e}" for e in results["errors"]] + [f"warning: {w}" for w in results["warnings"]]


def validate(path, full=False, profile=False):
    res = {"rng": check_rng(path), "sch_subset": check_sch(path)}
    if full:
        res["sch_full"] = validate_files([path], full=True)[str(path)]["sch_full"]
    if profile:
        res["sch_profile"] = profile_results([path])[str(path)]
    return res


def profile_results(paths, svrl_dir=None, svrl_names=None):
    """{str(path): sch_profile lines} for jp-mei/0.3 files, one Saxon run for all of them (the profile rules are
    compiled once and cached). If the engine cannot run, every file gets one line saying why (a failure)."""
    import schematron
    why = schematron.problems(profile=True)
    if why:
        return {str(p): [f"error: profile Schematron engine unavailable: {'; '.join(why)}"] for p in paths}
    many = schematron.validate_many(paths, svrl_dir=svrl_dir, svrl_names=svrl_names, xsl=schematron.build_profile())
    return {str(p): full_layer(many[str(Path(p))]) for p in paths}


def validate_files(paths, full=True, svrl_dir=None, svrl_names=None, profile=False, profile_svrl_dir=None):
    """{str(path): validate(path, full, profile)} with one Saxon run per Schematron layer for all files (SVRL kept
    in svrl_dir / profile_svrl_dir if given)."""
    out = {str(p): {"rng": check_rng(p), "sch_subset": check_sch(p)} for p in paths}
    if full:
        import schematron
        why = schematron.problems()
        if why:
            for r in out.values():
                r["sch_full"] = [f"error: full Schematron engine unavailable: {'; '.join(why)}"]
        else:
            many = schematron.validate_many(paths, svrl_dir=svrl_dir, svrl_names=svrl_names)
            for p in paths:
                out[str(p)]["sch_full"] = full_layer(many[str(Path(p))])
    if profile:
        for p, lines in profile_results(paths, svrl_dir=profile_svrl_dir, svrl_names=svrl_names).items():
            out[p]["sch_profile"] = lines
    return out


BAD = {  # (edit applied to a valid file, layers that must reject it)
    "unknown attribute": (lambda s: s.replace('<note ', '<note jp_deg="5" ', 1), ("rng",)),
    "deg out of range": (lambda s: re.sub(r'deg="\d"', 'deg="8"', s, count=1), ("rng",)),
    "trill without startid": (lambda s: re.sub(r'(<trill [^>]*?)startid="[^"]*"', r'\1', s, count=1),
                              ("sch_subset", "sch_full")),
    "dangling startid": (lambda s: re.sub(r'startid="#[^"]*"', 'startid="#nowhere"', s, count=1),
                         ("sch_subset", "sch_full")),
    "dangling facs": (lambda s: s.replace('facs="#z-', 'facs="#zz-', 1), ("sch_subset", "sch_full")),
    "staffDef without lines": (lambda s: s.replace(' lines="1"', '', 1), ("sch_subset", "sch_full")),
    "meiversion below the root": (lambda s: s.replace('<measure', '<measure meiversion="5.1"', 1),
                                  ("sch_subset", "sch_full")),
    "accid.ges equal to accid": (lambda s: s.replace('accid.ges="n"', 'accid.ges="n" accid="n"', 1),
                                 ("sch_subset", "sch_full")),
}


def self_test(good, full=True):
    text = Path(good).read_text(encoding="utf-8")
    with tempfile.TemporaryDirectory() as d:
        paths = [Path(good)]
        for k, (label, (edit, layers)) in enumerate(BAD.items()):
            bad_text = edit(text)
            assert bad_text != text, label
            p = Path(d) / f"bad{k}.mei"
            p.write_text(bad_text, encoding="utf-8")
            paths.append(p)
        res = validate_files(paths, full=full)
    ok = not any(res[str(paths[0])].values())
    print(f"{'ok ' if ok else 'BAD'}  valid file passes ({', '.join(res[str(paths[0])])}): {good}")
    for p, (label, (_, layers)) in zip(paths[1:], BAD.items()):
        for layer in layers:
            if layer not in res[str(p)]:
                continue
            rejected = bool(res[str(p)][layer])
            ok &= rejected
            print(f"{'ok ' if rejected else 'BAD'}  {layer} rejects: {label}")
    return ok


# ------------------------------------------------------------------ self-test of the profile layer (D43, 2026-12-13)

def profile_fixture():
    """A hand-authored W score + case record that reaches every profile rule, written by the library writer
    (jianpu_eval.jner.mei.to_mei): grace groups at the start of a layer, between anchors and in an unclear wrapper,
    a grace note and a rest with a null digit, a note with a null digit (no @deg), every mark and relation element,
    every annot role and a candidate set. Not from a source; never counted with real files."""
    sys.path.insert(0, str(ROOT / "src"))
    from jianpu_eval.jner.fixtures import make
    from jianpu_eval.jner.mei import to_mei
    from jianpu_eval.jner.model import Mark
    w = make("|| 1{staccato} 2'_{trill} 3,_ | b4-{fermata} 5.{prall} 6{叠音} 0 0 | 7{breath} 1 2 3 |.",
             score_id="profile-selftest")
    w.tonic, w.meter = "Bb", "2/4"
    w.anchors[7].digit = None                                    # a8: rest, digit unknown -> jp.digit.null
    w.anchors[10].digit = w.anchors[10].rel = None               # a11: note, digit unknown -> no @deg (P3 limit)
    w.anchors[0].note = "anchor note"
    w.marks[1].note = "review tool"
    w.marks.append(Mark("m9", "tenuto", None))                   # seen, target unknown

    def gn(nid, digit):
        return {"id": nid, "digit": digit, "octave_up": 0, "octave_down": 0, "accidental": "none", "underline": 1,
                "bbox": None}
    case = {"schema": "jner-case-rel/0.1", "score_id": w.score_id, "header_text": "1=bB 2/4", "relations": [
        {"id": "s1", "kind": "scope", "type": "slur", "start": "a1", "end": "a2", "cert": "high", "basis": "arc"},
        {"id": "g1", "kind": "grace", "type": "单倚音", "target": "a5", "side": "before", "cert": "high",
         "notes": [gn("n1", 6)]},
        {"id": "s2", "kind": "scope", "type": "上滑音", "start": "n1", "end": "a5", "cert": "high"},
        {"id": "g2", "kind": "grace", "type": "复倚音", "target": "a10", "side": "after", "cert": "low",
         "notes": [gn("n2", 2), gn("n3", None)]},
        {"id": "b1", "kind": "gap", "type": "breath", "after": "a3", "bar": "before", "cert": "high"},
        {"id": "b2", "kind": "gap", "type": "fermata", "after": "a6", "bar": None, "cert": "medium"},
        {"id": "u1", "kind": "attachment", "type": "trill", "candidates": ["a11", "a12"], "cert": "low"},
        {"id": "g3", "kind": "grace", "type": "单倚音", "target": "a1", "side": "before", "cert": "high",
         "notes": [gn("n4", 3)]}]}
    return to_mei(w, case)[0]


def _in_tag(xml_id, old, new):
    """Edit: replace `old` by `new` once inside the start tag of the element whose xml:id is `xml_id`."""
    def edit(s):
        m = re.search(r'<[^<>]*\bxml:id="%s"[^<>]*>' % re.escape(xml_id), s)
        assert m and m.group(0).count(old) == 1, (xml_id, old)
        return s[:m.start()] + m.group(0).replace(old, new) + s[m.end():]
    return edit


def _once(old, new):
    def edit(s):
        assert old in s, old
        return s.replace(old, new, 1)
    return edit


def _re(pattern, repl):
    def edit(s):
        out, n = re.subn(pattern, repl, s, count=1)
        assert n == 1, pattern
        return out
    return edit


def _move_text_annot(s):
    line = '<annot type="jp.text.note" plist="#a1">anchor note</annot>'
    assert s.count(line) == 1
    return s.replace(line, "", 1).replace("</measure>", line + "\n      </measure>", 1)


# (label, rule, edit of profile_fixture(), other layers that must reject it too). Each copy breaks one profile
# rule only: the self-test checks that sch-profile rejects it with asserts of that rule and no other, and that
# exactly the listed MEI layers reject it as well (empty: valid MEI 5.1, only the profile can tell).
PROFILE_BAD = [
    ("duplicate jp.up token", "P1", _in_tag("a3", 'type="', 'type="jp.up.0 '), ()),
    ("anchor without jp.dash", "P1", _in_tag("a6", " jp.dash.0", ""), ()),
    ("jp.acc.bogus", "P1", _in_tag("a6", "jp.acc.none", "jp.acc.bogus"), ()),
    ("negative count jp.ul.-1", "P1", _in_tag("a5", "jp.ul.0", "jp.ul.-1"), ()),
    ("jp.digit.null on a note anchor", "P1", _in_tag("a12", 'jp.dash.0"', 'jp.dash.0 jp.digit.null"'), ()),
    ("grace note with @dur", "P2", _in_tag("n1", 'deg="6"', 'deg="6" dur="8"'), ()),
    ("grace note with jp.aug.0", "P2", _in_tag("n2", 'jp.ul.1"', 'jp.ul.1 jp.aug.0"'), ()),
    ("grace note with @deg and jp.digit.null", "P2", _in_tag("n2", 'jp.ul.1"', 'jp.ul.1 jp.digit.null"'), ()),
    ('@deg="3+" (Humdrum-style suffix)', "P3", _in_tag("a12", 'deg="3"', 'deg="3+"'), ()),
    ("rest with @deg", "P3", _in_tag("a7", 'dur="4"', 'deg="5" dur="4"'), ("rng",)),
    ("note with written @accid", "P4", _in_tag("a4", 'accid.ges="ff"', 'accid="f" accid.ges="ff"'), ()),
    ("derived pitch without @oct", "P5", _in_tag("a6", ' oct="5"', ""), ()),
    ("@pname not on the digit's letter", "P5", _in_tag("a6", 'pname="g"', 'pname="a"'), ()),
    ("derived pitch without 1=X (keySig removed)", "P5", _once('<keySig pname="b" accid="f" />', ""), ()),
    ("keySig with @sig", "P6", _once('<keySig pname="b"', '<keySig sig="2f" pname="b"'), ("sch_subset",)),
    ('staffDef lines.visible="true"', "P6", _once('lines.visible="false"', 'lines.visible="true"'), ()),
    ('measure right="dashed" (not in BARS)', "P7", _once('<measure right="end">', '<measure right="dashed">'), ()),
    ("@left on a later measure", "P7", _once('<measure right="single">', '<measure left="single" right="single">'),
     ()),
    ('graceGrp grace="acc"', "P8", _in_tag("g1", 'grace="unknown"', 'grace="acc"'), ()),
    ('graceGrp attach="unknown"', "P8", _in_tag("g1", 'attach="post"', 'attach="unknown"'), ()),
    ('0.2-style attach="pre" on a before-grace at the start of a layer', "P8",
     _in_tag("g3", 'attach="post"', 'attach="pre"'), ()),
    ("graceGrp @type with a second token", "P8", _in_tag("g1", 'type="jp.mark.单倚音"',
                                                        'type="jp.mark.单倚音 jp.target.single"'), ()),
    ("extMeta label jp-mei/0.2", "P8", _once('{"profile": "jp-mei/0.3"', '{"profile": "jp-mei/0.2"'), ()),
    ("jp.scope annot without @endid", "P9", _in_tag("s2", ' endid="#a5"', ""), ()),
    ("jp.text.note outside notesStmt", "P9", _move_text_annot, ()),
    ("jp.text.note with xml:id", "P9", _once('<annot type="jp.text.note" plist="#a1">',
                                             '<annot xml:id="t1" type="jp.text.note" plist="#a1">'), ()),
    ("jp.text.note with empty text", "P9", _once('plist="#a1">anchor note</annot>', 'plist="#a1"></annot>'), ()),
    ("target-unknown mark with @plist", "P9", _in_tag("m9", 'type=', 'plist="#a1" type='), ()),
    ("gap annot placed by @startid", "P9", _in_tag("b2", 'plist="#a6"', 'startid="#a6"'), ()),
    ("gap breath with jp.bar.middle", "P9", _in_tag("b1", "jp.bar.before", "jp.bar.middle"), ()),
    ("annot with no role (jp.target.single dropped)", "P9", _in_tag("m5", " jp.target.single", ""), ()),
    ("breath placed by @tstamp", "P9", _in_tag("m6", 'startid="#a9"', 'tstamp="1"'), ("sch_subset",)),
    ('prall mordent form="lower"', "P10", _in_tag("m4", 'form="upper"', 'form="lower"'), ()),
    ("mordent without jp.mark.prall", "P10", _in_tag("m4", ' type="jp.mark.prall"', ""), ()),
    ("jp.foo.1", "P11", _in_tag("m2", 'staff="1"', 'staff="1" type="jp.foo.1"'), ()),
    ("jp.* token on a trill", "P11", _in_tag("m2", 'staff="1"', 'staff="1" type="jp.mark.trill"'), ()),
    ("token without value (jp.mark.)", "P11", _in_tag("g1", 'type="jp.mark.单倚音"', 'type="jp.mark."'), ()),
    ("fermata without xml:id", "P12", _in_tag("m3", 'xml:id="m3" ', ""), ()),
    ("candidates with different @cert", "P13", _re(r'<unclear cert="low">(\s*<trill xml:id="u1-2")',
                                                   r'<unclear cert="medium">\1'), ()),
    ("candidate ids not <id>-1, <id>-2", "P13", _in_tag("u1-2", 'xml:id="u1-2"', 'xml:id="u1-x"'), ()),
]
MEI_LAYERS = ("rng", "sch_subset", "sch_full")


def profile_self_test():
    """The writer's output and the docs example pass all four layers; every PROFILE_BAD copy is rejected by
    sch-profile through its own rule only, and by exactly the MEI layers listed. Needs Java and the jars."""
    import schematron
    why = schematron.problems(profile=True) + schematron.problems()
    if why:
        print(f"BAD  profile self-test cannot run: {'; '.join(why)}")
        return False
    good = profile_fixture()
    rules = sorted({r for _, r, _, _ in PROFILE_BAD}, key=lambda r: int(r[1:]))
    with tempfile.TemporaryDirectory() as d:
        paths = [Path(d) / "fixture.mei", ROOT / "encodings/examples/dev10-01.mei"]
        paths[0].write_text(good, encoding="utf-8")
        for k, (label, _, edit, _) in enumerate(PROFILE_BAD):
            bad = edit(good)
            assert bad != good, label
            p = Path(d) / f"pbad{k:02d}.mei"
            p.write_text(bad, encoding="utf-8")
            paths.append(p)
        res = validate_files(paths, full=True, profile=True)
        ids = schematron.validate_many(paths, xsl=schematron.build_profile())
    ok = True
    for p, what in zip(paths[:2], ("writer output (profile_fixture)", "encodings/examples/dev10-01.mei")):
        passed = not any(res[str(p)].values())
        ok &= passed
        print(f"{'ok ' if passed else 'BAD'}  {what} passes all four layers"
              + ("" if passed else f": {res[str(p)]}"))
    print(f"profile rules with a bad copy: {', '.join(rules)}")
    for p, (label, rule, _, others) in zip(paths[2:], PROFILE_BAD):
        fired = sorted(set(ids[str(p)]["failed_ids"]))
        rejecting = tuple(layer for layer in MEI_LAYERS if res[str(p)][layer])
        own = bool(fired) and all((i or "").split("-")[0] == rule for i in fired)
        good_layers = rejecting == tuple(others)
        ok &= bool(res[str(p)]["sch_profile"]) and own and good_layers
        print(f"{'ok ' if own and good_layers else 'BAD'}  {rule}: {label}  [sch_profile: {', '.join(fired) or 'none'};"
              f" also rejected by: {', '.join(rejecting) or 'none'}"
              + ("" if good_layers else f" (expected: {', '.join(others) or 'none'})") + "]")
    return ok


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="*")
    ap.add_argument("--self-test", action="store_true")
    ap.add_argument("--no-full", action="store_true", help="skip the full Schematron layer")
    ap.add_argument("--profile", action="store_true", help="add the profile Schematron layer (jp-mei/0.3 files)")
    args = ap.parse_args()
    if args.self_test:
        ok = self_test(ROOT / "encodings/examples/dev10-01.mei", full=not args.no_full)
        if not args.no_full:                       # the profile layer needs Java, like the full Schematron
            ok = profile_self_test() and ok
        sys.exit(0 if ok else 1)
    failed = False
    results = validate_files(args.files, full=not args.no_full, profile=args.profile)
    for f in args.files:
        res = results[str(f)]
        status = "valid" if not any(res.values()) else "INVALID"
        failed |= status != "valid"
        print(f"{status}  {f}")
        for layer, errs in res.items():
            for e in errs:
                print(f"   {layer}: {e}")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
