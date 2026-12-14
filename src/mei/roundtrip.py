"""Round trip W (+ case record) -> MEI (profile jianpu_eval.jner.mei.PROFILE) -> W, field by field (docs/mei_profile.md §5).

  python scripts/mei/roundtrip.py          # writes docs/mei_profile/examples/*.mei, roundtrip_diff.{md,json}

Examples written and checked:
  note-rest            hand-authored: one note (5 with an upper dot and one underline) and one rest
  accidental           hand-authored: printed flat on 7 in 1=D (sounds C natural) next to an unmarked 7 (C#)
  dev10-01             the human-checked GT of experiments/jner_v01/fragments/dev10/dev10-01, unchanged
  dev10-01-relations   the same GT plus a case record: the slur a9-a10 that the label draws but W has no field
                       for, and two hand-authored fixtures (a mark with unknown target, a mark with two
                       candidate targets). Fixtures are named in the file's provenance; they are not source facts.
All 30 jner_v01 GT files (dev10 + test20) are also round-tripped; their MEI goes to data/mei/roundtrip/ (not
tracked). Every MEI file must pass scripts/mei/validate.py: RNG, the Schematron subset and (since 2026-12-03, N3)
the full embedded Schematron run by Saxon + SchXslt (one Saxon run for all files).
"""

import copy
import json
import sys
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))
sys.path.insert(0, str(ROOT / "src" / "mei"))
from jianpu_eval.jner.fixtures import make  # noqa: E402
from jianpu_eval.jner.mei import CASE_SCHEMA, PROFILE, from_mei, to_mei  # noqa: E402
from jianpu_eval.jner.model import Mark, WScore  # noqa: E402
from validate import validate_files  # noqa: E402

OUT = ROOT / "build" / "roundtrip_examples"
EX = OUT / "examples"
BULK = OUT / "gt30"
GT30 = ROOT / "encodings" / "gt30"

# how each W field is carried (docs/mei_profile.md §3); the diff table checks the claim
CARRIER = {
    "score_id": "native: titleStmt/title",
    "tonic": "native: staffDef/keySig @pname @accid",
    "meter": "native: staffDef/meterSig @count @unit",
    "start_barline": "native: first measure/@left",
    "end_barline": "native: last measure/@right",
    "side": "opaque: meiHead/extMeta JSON",
    "capabilities": "opaque: meiHead/extMeta JSON",
    "status": "opaque: meiHead/extMeta JSON",
    "provenance": "opaque: meiHead/extMeta JSON",
    "review": "opaque: meiHead/extMeta JSON",
    "anchor.order": "native: document order of note/rest",
    "anchor.id": "native: @xml:id",
    "anchor.kind": "native: element note / rest",
    "anchor.digit": "native: note/@deg (rest: implied 0)",
    "anchor.octave_up": "vocabulary: @type jp.up.N",
    "anchor.octave_down": "vocabulary: @type jp.down.N",
    "anchor.accidental": "vocabulary: @type jp.acc.X (printed sign)",
    "anchor.underline": "vocabulary: @type jp.ul.N",
    "anchor.aug_dots": "vocabulary: @type jp.aug.N",
    "anchor.dashes": "vocabulary: @type jp.dash.N",
    "anchor.rel": "native: @pname @oct @accid.ges (sounding; octave by convention)",
    "anchor.dur": "native: @dur @dots (Western value of the derived duration)",
    "anchor.bbox": "native: @facs -> zone (integer pixels)",
    "anchor.src": "not carried",
    "anchor.note": "vocabulary: notesStmt/annot jp.text.note @plist (0.2)",
    "boundary": "native: measure split + measure/@right",
    "mark.type": "native element (trill, fermata, artic) or vocabulary @type jp.mark.X",
    "mark.target": "native: @startid / artic parent; null target: annot jp.target.unknown",
    "mark.src": "not carried",
    "mark.note": "vocabulary: notesStmt/annot jp.text.note @plist (0.2)",
    "case.scope": "native: slur @startid @endid; cert other than high: unclear/@cert wrapper",
    "case.candidates": "native: choice of unclear/@cert, one mark element per candidate",
    "case.gap": "native: breath @startid + vocabulary @type jp.gap.after jp.bar.before|after",
    "case.grace": "native: graceGrp @attach @grace=unknown + note @deg, vocabulary jp.* tokens",
    "case.grace.bbox": "native: note/@facs -> zone (integer pixels)",
    "case.basis": "vocabulary: notesStmt/annot jp.text.basis @plist (0.2)",
    "case.header_text": "vocabulary: notesStmt/annot jp.text.header (0.2)",
}
ANCHOR_KEYS = ("id", "kind", "digit", "octave_up", "octave_down", "accidental", "underline", "aug_dots", "dashes",
               "rel", "dur", "bbox", "src", "note")


def examples():
    gt = WScore.load(GT30 / "dev10-01.w.json")
    note_rest = make("5'_ 0", score_id="note-rest")
    note_rest.tonic = "C"                                         # no meter: two anchors are not a full bar
    note_rest.provenance = {"material_type": "hand_authored_fixture", "spec": "hand-authored: one note and one rest"}
    acc = make("b7 | 7", score_id="accidental")
    acc.tonic, acc.meter = "D", "1/4"
    acc.provenance = {"material_type": "hand_authored_fixture",
                      "purpose": "printed flat on 7 in 1=D sounds C natural; unmarked 7 sounds C sharp"}
    rel = copy.deepcopy(gt)
    rel.score_id = "dev10-01-relations"
    rel.marks.append(Mark("x1", "fermata", None))
    rel.provenance = {**rel.provenance, "fixture_additions": {
        "x1": "hand-authored: a fermata seen with unknown target (W-native null target); not in the source",
        "u1": "hand-authored: a trill whose target is a12 or a13; not in the source"}}
    case = {"schema": CASE_SCHEMA, "score_id": rel.score_id, "relations": [
        {"id": "s1", "kind": "scope", "type": "slur", "start": "a9", "end": "a10", "cert": "high",
         "basis": "label fragment.jly writes 3' ( | 3' ); the arc is drawn on page.png (checked by eye)"},
        {"id": "u1", "kind": "attachment", "type": "trill", "candidates": ["a12", "a13"], "cert": "low",
         "basis": "hand-authored fixture"}]}
    return [("note-rest", note_rest, None), ("accidental", acc, None), ("dev10-01", gt, None),
            ("dev10-01-relations", rel, case)]


def norm(v):
    return str(v) if isinstance(v, Fraction) else v


def compare(w, back, case, case_back):
    """[(field, item, original, read back)] for every compared value."""
    rows = []
    for f in ("score_id", "tonic", "meter", "start_barline", "end_barline", "side", "capabilities", "status",
              "provenance", "review"):
        rows.append((f, "", getattr(w, f), getattr(back, f)))
    rows.append(("anchor.order", "", [a.id for a in w.anchors], [a.id for a in back.anchors]))
    got = {a.id: a for a in back.anchors}
    for a in w.anchors:
        b = got.get(a.id)
        for k in ANCHOR_KEYS:
            rows.append((f"anchor.{k}", a.id, norm(getattr(a, k)), norm(getattr(b, k)) if b else "<missing>"))
    rows.append(("boundary", "", sorted((b.left, b.right, b.type) for b in w.boundaries),
                 sorted((b.left, b.right, b.type) for b in back.boundaries)))
    got = {m.id: m for m in back.marks}
    for m in w.marks:
        b = got.get(m.id)
        for k in ("type", "target", "src", "note"):
            rows.append((f"mark.{k}", m.id, getattr(m, k), getattr(b, k) if b else "<missing>"))
    extra = set(got) - {m.id for m in w.marks}
    if extra:
        rows.append(("mark.extra", "", [], sorted(extra)))
    if case:
        got = {r["id"]: r for r in (case_back or {}).get("relations", [])}
        for r in case["relations"]:
            b = got.get(r["id"], {})
            if r["kind"] == "scope":
                rows.append(("case.scope", r["id"], [r["type"], r["start"], r["end"], r.get("cert")],
                             [b.get("type"), b.get("start"), b.get("end"), b.get("cert")]))
            elif r["kind"] == "gap":
                rows.append(("case.gap", r["id"], [r["type"], r["after"], r.get("bar"), r.get("cert")],
                             [b.get("type"), b.get("after"), b.get("bar"), b.get("cert")]))
            elif r["kind"] == "grace":
                strip = lambda ns: [{k: v for k, v in n.items() if k != "bbox"} for n in ns or []]
                rows.append(("case.grace", r["id"], [r["type"], r["target"], r["side"], r.get("cert"), strip(r["notes"])],
                             [b.get("type"), b.get("target"), b.get("side"), b.get("cert"), strip(b.get("notes"))]))
                rows.append(("case.grace.bbox", r["id"], [n.get("bbox") for n in r["notes"]],
                             [n.get("bbox") for n in b.get("notes") or []]))
            else:
                rows.append(("case.candidates", r["id"], [r["type"], r["candidates"], r.get("cert")],
                             [b.get("type"), b.get("candidates"), b.get("cert")]))
            rows.append(("case.basis", r["id"], r.get("basis"), b.get("basis")))
        rows.append(("case.header_text", "", case.get("header_text"), (case_back or {}).get("header_text")))
    return rows


def roundtrip(name, w, case, out_dir):
    text, warn = to_mei(w, case)
    path = out_dir / f"{name}.mei"
    path.write_text(text, encoding="utf-8")
    back, case_back, warn_back = from_mei(text)
    rows = compare(w, back, case, case_back)
    return {"name": name, "file": str(path.relative_to(ROOT)), "valid": None, "validation": None,
            "write_warnings": warn, "read_warnings": warn_back, "rows": rows, "w_side_errors": [],
            "case_back": case_back}


def validate_all(results):
    """Fill in "validation" and "valid" for every result: RNG, subset and full Schematron (one Saxon run)."""
    res = validate_files([ROOT / r["file"] for r in results], full=True)
    for r in results:
        r["validation"] = res[str(ROOT / r["file"])]
        r["valid"] = not any(r["validation"].values())


def summarize(results):
    """field -> {compared, equal, differ, examples}; empty strings and nulls on both sides count as equal."""
    table = {}
    for res in results:
        for f, item, a, b in res["rows"]:
            t = table.setdefault(f, {"compared": 0, "equal": 0, "differ": 0, "nonempty": 0, "examples": []})
            t["compared"] += 1
            t["nonempty"] += a not in (None, "", [])
            if same_value(a, b):
                t["equal"] += 1
            else:
                t["differ"] += 1
                if len(t["examples"]) < 3:
                    t["examples"].append(f"{res['name']} {item}: {short(a)} -> {short(b)}")
    return table


def same_value(a, b):
    """Equal, or both "nothing" (None, "" or []); 0 is a value, not nothing (0 is not in that tuple)."""
    return a == b or (a in (None, "", []) and b in (None, "", []))


def short(v):
    s = json.dumps(v, ensure_ascii=False, default=str)
    return s if len(s) <= 60 else s[:57] + "..."


def status_of(field, t):
    carrier = CARRIER.get(field, "?")
    if t["differ"] == 0:                     # "kept" needs at least one non-empty value read back equal
        return "kept" if t.get("nonempty", 1) else "kept (only empty values seen)"
    return "lost" if carrier.startswith("not carried") else "lossy"


def write_report(examples_res, bulk_res):
    lines = [
        f"# {PROFILE} round-trip differences",
        "",
        f"Generated by `src/mei/roundtrip.py`. Profile {PROFILE}, MEI 5.1 (`PROFILE.md`).",
        "W → MEI → W, compared field by field. *kept* = every compared value read back equal; *lossy* = carried "
        "but some values changed; *lost* = not carried and some non-empty value was dropped. A field that is not "
        "carried but was empty in every compared item shows as *kept (only empty values seen)*: that is not "
        "evidence the profile carries it.",
        "",
        "## Files",
        "",
        "| example | MEI file | RNG | Schematron subset | full Schematron | anchors | marks | case relations |",
        "|---|---|---|---|---|---:|---:|---:|",
    ]
    for r in examples_res:
        v = r["validation"]
        n_a = len({i for f, i, *_ in r["rows"] if f == "anchor.id"})
        n_m = len({i for f, i, *_ in r["rows"] if f == "mark.type"})
        n_c = len({i for f, i, *_ in r["rows"] if f.startswith("case.") and f not in ("case.basis", "case.header_text")})
        lines.append(f"| {r['name']} | `{r['file']}` | {'pass' if not v['rng'] else 'FAIL'} | "
                     f"{'pass' if not v['sch_subset'] else 'FAIL'} | {'pass' if not v['sch_full'] else 'FAIL'} | "
                     f"{n_a} | {n_m} | {n_c} |")
    for title, res in (("Examples (4 files)", examples_res), (f"All jner_v01 GT files ({len(bulk_res)})", bulk_res)):
        table = summarize(res)
        lines += ["", f"## Field table: {title}", "",
                  "| W field | carried by | compared | equal | differ | status | first differences |",
                  "|---|---|---:|---:|---:|---|---|"]
        for f in CARRIER:
            if f not in table:
                continue
            t = table[f]
            lines.append(f"| `{f}` | {CARRIER[f]} | {t['compared']} | {t['equal']} | {t['differ']} | "
                         f"{status_of(f, t)} | {'<br>'.join(e.replace('|', '¦') for e in t['examples'])} |")
        for f in table:
            if f not in CARRIER:
                lines.append(f"| `{f}` | (unexpected) | {table[f]['compared']} | | {table[f]['differ']} | "
                             f"UNEXPECTED | {'<br>'.join(table[f]['examples'])} |")
        invalid = [r["name"] for r in res if not r["valid"]]
        lines += ["", f"MEI validity: {len(res) - len(invalid)}/{len(res)} files pass RNG + Schematron subset + full Schematron (0 errors, 0 warnings)"
                  + (f"; failing: {', '.join(invalid)}" if invalid else "") + "."]
    rel = next(r for r in examples_res if r["name"] == "dev10-01-relations")
    lines += ["", "## What W itself cannot hold (dev10-01-relations)", "",
              "Read back with `from_mei`, the slur `s1` and the candidate-target trill `u1` come back only in the "
              "case record, never in W: W's `Mark` has one `target`. Reader warnings:", ""]
    lines += [f"- {w}" for w in rel["read_warnings"]]
    lines += ["", "Writer warnings for the same file, other than per-anchor bbox rounding and src text:", ""]
    lines += [f"- {w}" for w in rel["write_warnings"] if "bbox" not in w and "src text" not in w]
    (OUT / "roundtrip_diff.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    json.dump({"profile": PROFILE, "examples": examples_res, "bulk_summary": summarize(bulk_res),
               "bulk_valid": [r["valid"] for r in bulk_res].count(True), "bulk_n": len(bulk_res)},
              open(OUT / "roundtrip_diff.json", "w", encoding="utf-8"), ensure_ascii=False, indent=1, default=str)


def main():
    EX.mkdir(parents=True, exist_ok=True)
    BULK.mkdir(parents=True, exist_ok=True)
    ex = []
    for name, w, case in examples():
        r = roundtrip(name, w, case, EX)
        if case:
            (EX / f"{name}.case.json").write_text(json.dumps(case, ensure_ascii=False, indent=1) + "\n",
                                                  encoding="utf-8")
        ex.append(r)
    # the 30 human-checked GT files only: fragments/ also holds n4key80/ (N4, D38) since 2026-12-03
    gt = sorted(GT30.glob("*.w.json"))
    bulk = [roundtrip(p.name[: -len(".w.json")], WScore.load(p), None, BULK) for p in gt]
    validate_all(ex + bulk)
    write_report(ex, bulk)
    for r in ex + bulk:
        print(f"{'valid' if r['valid'] else 'INVALID':8} {r['name']}")
        if not r["valid"]:
            print("   ", r["validation"])
    print(f"wrote {OUT / 'roundtrip_diff.md'}")
    sys.exit(0 if all(r["valid"] for r in ex + bulk) else 1)


if __name__ == "__main__":
    main()
