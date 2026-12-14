"""Write every jp-mei/0.3 encoding of this release from its inputs, with the library writer (jianpu_eval.jner.mei.to_mei).

    python src/repro/encode.py --check             # write into a temporary folder, compare byte for byte with encodings/
    python src/repro/encode.py --out build/enc     # write into build/enc/<group>/

Groups and inputs (all under encodings/):

  dizi15     dizi15/<name>.w.json (+ <name>.case.json)   15 checked dizi excerpts (written view W + case record)
  gt30       gt30/<name>.w.json                          30 recognizer-test references (rendered public-domain lines)
  fixtures   fixtures() below                            7 hand-authored fixtures for uncertainty and text edge cases
  examples   roundtrip.examples()                        4 profile examples
  legend     legend/dizi_marks.json                      36 legend types, each in a two-note example (legend.mei_of)

The MEI files in encodings/ were written by exactly this code; --check shows that they still are.
"""

import argparse
import filecmp
import json
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "src" / "mei"))
from jianpu_eval.jner.fixtures import make  # noqa: E402
from jianpu_eval.jner.legend import load_legend, mei_of  # noqa: E402
from jianpu_eval.jner.mei import CASE_SCHEMA, to_mei, validate_case  # noqa: E402
from jianpu_eval.jner.model import Mark, WScore, validate as validate_w  # noqa: E402
from roundtrip import examples as profile_examples  # noqa: E402

ENC = ROOT / "encodings"


def dizi15():
    out = []
    for p in sorted((ENC / "dizi15").glob("*.w.json")):
        name = p.name[: -len(".w.json")]
        cp = p.with_name(f"{name}.case.json")
        out.append((name, WScore.load(p), json.load(open(cp, encoding="utf-8")) if cp.exists() else None, {}))
    return out


def gt30():
    return [(p.name[: -len(".w.json")], WScore.load(p), None, {}) for p in sorted((ENC / "gt30").glob("*.w.json"))]


def gn(nid, digit, **kw):
    return {"id": nid, "digit": digit, "octave_up": 0, "octave_down": 0, "accidental": "none", "underline": 0,
            "bbox": None, **kw}


def fixtures():
    """Hand-authored fixtures for what the dizi excerpts do not contain. Never counted with the excerpts.
    (Unchanged copy of the fixtures used for the paper's round trip.)"""
    def w_of(text, sid, tonic="C", meter=None):
        w = make(text, score_id=sid)
        w.tonic, w.meter = tonic, meter
        for a in w.anchors:
            a.src = ""                                            # fixtures carry no source tokens
        for m in w.marks:
            m.src = ""
        w.provenance = {"material_type": "hand_authored_fixture", "experiment": "mei_extension_v01"}
        return w

    fx = []
    w = w_of("1 2 3 | 4 5 6 |.", "fx-uncertain-scope", meter="3/4")
    fx.append(("fx-uncertain-scope", w, {"relations": [
        {"id": "s1", "kind": "scope", "type": "slur", "start": "a1", "end": "a3", "cert": "medium",
         "basis": "arc end is above the gap between a3 and a4; read as a3"},
        {"id": "s2", "kind": "scope", "type": "tie", "start": "a3", "end": "a4", "cert": "low",
         "basis": "same pitch? the printed a4 is 4, so a tie is unlikely; kept as printed"},
        {"id": "s3", "kind": "scope", "type": "下滑音", "start": "a4", "end": "a6", "cert": "low",
         "basis": "下滑音 line could end on a5 or a6"}]},
               "scope cert medium/low on slur, tie and a vocabulary scope, each with a basis"))
    w = w_of("6- 5 | 3 5 | 1 |.", "fx-uncertain-gap", meter="2/4")
    fx.append(("fx-uncertain-gap", w, {"relations": [
        {"id": "b1", "kind": "gap", "type": "breath", "after": "a2", "bar": "before", "cert": "low",
         "basis": "∨ printed on the bar line; before or after it is unclear"},
        {"id": "b2", "kind": "gap", "type": "循环换气", "after": "a4", "bar": "after", "cert": "medium",
         "basis": "symbol partly covered by a page stain"}]},
               "gap marks with cert low/medium (native breath and vocabulary annot), with basis"))
    w = w_of("5 6 | 1' 2", "fx-uncertain-grace")
    fx.append(("fx-uncertain-grace", w, {"relations": [
        {"id": "g1", "kind": "grace", "type": "复倚音", "target": "a2", "side": "before", "cert": "low",
         "notes": [gn("n1", 1, octave_up=1, underline=2), gn("n2", 2, accidental="sharp")],
         "basis": "small digits might be fingering numbers"},
        {"id": "g2", "kind": "grace", "type": "单倚音", "target": "a4", "side": "after", "cert": "medium",
         "notes": [gn("n3", 5, underline=1)], "basis": "赠音 or the next bar's grace note"}]},
               "grace groups with cert low/medium and basis"))
    w = w_of("1 2 3 4 5", "fx-candidates")
    fx.append(("fx-candidates", w, {"relations": [
        {"id": "u1", "kind": "attachment", "type": "trill", "candidates": ["a1", "a2"], "cert": "low",
         "basis": "tr printed between a1 and a2"},
        {"id": "u2", "kind": "attachment", "type": "打音", "candidates": ["a3", "a4", "a5"], "cert": "medium",
         "basis": "打音 sign over the beam of three notes"},
        {"id": "u3", "kind": "attachment", "type": "staccato", "candidates": ["a4", "a5"], "cert": "unknown",
         "basis": ""}]},
               "candidate-target attachments (native trill, vocabulary 打音, artic staccato) with basis; one empty"))
    w = w_of("1{trill} 2", "fx-unknown-target")
    w.marks[0].note = "review tool"
    w.marks.append(Mark("m9", "fermata", None, note="fermata seen above the system, target unknown"))
    w.marks.append(Mark("m10", "气震音", None, note="气震音 printed in the margin"))
    fx.append(("fx-unknown-target", w, None, "marks with target unknown (W null target) that carry a note"))
    w = w_of("1{trill}{accent} 2{叠音} | 3 4 | 5- 6 |.", "fx-text-edge", meter="2/4")
    w.anchors[0].note = "气震音在小节后两拍"
    w.anchors[1].note = 'a < b & c > d "q" \'s\' ]]> <!-- x -->'
    w.anchors[2].note = "line one\nline two\t(tab)"
    w.anchors[3].note = "  leading and trailing spaces  "
    w.anchors[4].note = "😀 U+1F600 outside the BMP"
    w.marks[0].note, w.marks[1].note, w.marks[2].note = "trill text", "accent text", "叠音：标记文字"
    fx.append(("fx-text-edge", w, {"header_text": "1=C（C调曲笛 筒音作5）<header & text>", "relations": [
        {"id": "s1", "kind": "scope", "type": "slur", "start": "a1", "end": "a2", "cert": "high",
         "basis": "scope on the same anchor as two marks and a note"},
        {"id": "u1", "kind": "attachment", "type": "fermata", "candidates": ["a1", "a2"], "cert": "medium",
         "basis": "candidate set including the same anchor"}]},
               "Chinese, XML special characters, ]]>, comment markup, multi-line, edge spaces, astral character; "
               "several texts around one anchor (its note, two marks, a scope, a candidate set); header text"))
    w = w_of("1 2", "fx-refused-text")
    w.anchors[0].note = "windows\r\nline end"
    w.anchors[1].note = "bell\x07"
    fx.append(("fx-refused-text", w, None,
               "text XML 1.0 cannot hold unchanged: the writer must refuse it with a warning (expected loss)"))
    out = []
    for name, w, case, purpose in fx:
        if case is not None:
            case = {"schema": CASE_SCHEMA, "score_id": w.score_id, **case}
            assert not validate_case(case, w), (name, validate_case(case, w))
        assert not validate_w(w), (name, validate_w(w))
        out.append((name, w, case, {"purpose": purpose}))
    return out


def examples():
    return [(name, w, case, {}) for name, w, case in profile_examples()]


def legend():
    rows = load_legend()["rows"]
    return [(f"{row['id']}-{k + 1}", t["type"], t["record_as"]) for row in rows for k, t in enumerate(row["types"])]


def write_all(out):
    """Write every group into out/<group>/. Returns {group: [file paths]}."""
    files = {}
    for g, items in (("dizi15", dizi15()), ("gt30", gt30()), ("fixtures", fixtures()), ("examples", examples())):
        d = out / g
        d.mkdir(parents=True, exist_ok=True)
        files[g] = []
        for name, w, case, meta in items:
            text, _ = to_mei(w, case)
            p = d / f"{name}.mei"
            p.write_text(text, encoding="utf-8")
            files[g].append(p)
            if g == "fixtures":
                (d / f"{name}.json").write_text(json.dumps({"purpose": meta["purpose"], "w": w.to_dict(), "case": case},
                                                           ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
            if g == "examples" and case:
                (d / f"{name}.case.json").write_text(json.dumps(case, ensure_ascii=False, indent=1) + "\n",
                                                     encoding="utf-8")
    d = out / "legend"
    d.mkdir(parents=True, exist_ok=True)
    files["legend"] = []
    for name, t, record_as in legend():
        _, ok, text = mei_of(t, record_as)
        if not ok:
            raise SystemExit(f"legend type {t} ({record_as}) does not read back")
        p = d / f"{name}.mei"
        p.write_text(text, encoding="utf-8")
        files["legend"].append(p)
    return files


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--out", type=Path, help="write the encodings here")
    ap.add_argument("--check", action="store_true", help="compare with encodings/ byte for byte")
    a = ap.parse_args()
    if not a.out and not a.check:
        ap.error("give --out or --check")
    if a.out:
        files = write_all(a.out)
        print({g: len(v) for g, v in files.items()})
    if a.check:
        with tempfile.TemporaryDirectory() as d:
            files = write_all(Path(d))
            bad, n = [], 0
            for g in files:
                for p in sorted(Path(d, g).iterdir()):
                    n += 1
                    ref = ENC / g / p.name
                    if not ref.exists() or not filecmp.cmp(p, ref, shallow=False):
                        bad.append(f"{g}/{p.name}")
            print(f"{n} files written, {n - len(bad)} identical to encodings/, {len(bad)} differ")
            for b in bad:
                print("  DIFFERS:", b)
            sys.exit(1 if bad else 0)


if __name__ == "__main__":
    main()
