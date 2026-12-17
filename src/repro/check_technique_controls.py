"""Paired controls for the jp-mei/0.3 dizi case study. Python 3.11+.
Run python3 -B check_technique_controls.py /path/to/release
or run from the release root without an argument. Inputs stay unchanged.

Compares note-level marks and encoded relations using the released alignment.
Uses the released relation tuples and a separate multiset check for single-note
marks, avoiding the event diagnostic that requires known relative pitches.
Replays the 247 technique mutations to check sensitivity before reporting.
Checks unchanged copies of the source records and consistent XML ID changes
in released MEI. The latter compares two MEI readbacks to isolate renaming.
Neither is a measure of recognition accuracy or a test of all equivalences.
"""
from collections import Counter
import sys
from pathlib import Path
from xml.etree import ElementTree as ET

root = Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
if not (root / "src/repro/case_study.py").is_file():
    sys.exit("Supply the release root containing src/repro/case_study.py")
sys.path.insert(0, str(root / "src/repro"))
import case_study as cs

from jianpu_eval.jner.align import align

def rename_ids(text):
    tree = ET.fromstring(text)
    key = "{http://www.w3.org/XML/1998/namespace}id"
    ids = [e.get(key) for e in tree.iter() if key in e.attrib]
    if not ids or len(set(ids)) != len(ids):
        raise ValueError("Expected unique XML IDs")
    new = {old: "control_" + str(i) for i, old in enumerate(ids)}
    for element in tree.iter():
        if key in element.attrib:
            element.set(key, new[element.get(key)])
        for attr, value in list(element.items()):
            if value.startswith("#"):
                element.set(attr, " ".join("#" + new[ref[1:]] for ref in value.split()))
    return ET.tostring(tree, encoding="unicode")


def compare(w, case, pred, pcase):
    problems = cs.validate(pred) + cs.validate_case(pcase, pred)
    if problems:
        raise ValueError(problems)
    pairs = {pred.anchors[j].id: w.anchors[i].id
             for i, j in align(w.anchors, pred.anchors)["pairs"]}
    a = cs.relation_tuples(case, {x.id: x.id for x in w.anchors})
    b = cs.relation_tuples(pcase, pairs)
    rel = cs.prf(a, b)
    mark = cs.prf(Counter((m.type, m.target) for m in w.marks),
                  Counter((m.type, pairs.get(m.target, ("unpaired", m.id))) for m in pred.marks))
    return (mark["TP"] + rel["TP"], mark["FP"] + mark["FN"], rel["FP"] + rel["FN"])


def main():
    rows, pending = cs.load_excerpts()
    if pending or len(rows) != 15:
        raise ValueError("Expected the 15 checked excerpts in jp-mei/0.3")
    mutations = []
    results = {"unchanged": [], "renamed": []}
    print("excerpt,control,matched,mark_differences,relation_differences")
    for row in rows:
        w, case = row["w"], row["case"]
        for item in cs.perturbations(w, case):
            if len(item) == 5 and item[0] != "core_digit":
                mutations.append(compare(w, case, item[3], item[4]))
        results["unchanged"].append(compare(w, case, *cs.clone(w, case)))
        path = root / "encodings/dizi15" / (row["id"].replace("/", "_") + ".mei")
        raw = path.read_text(encoding="utf8")
        ref, rc, warnings = cs.from_mei(raw)
        pred, pc, other = cs.from_mei(rename_ids(raw))
        if warnings != other or any("returned in the case record only" not in msg for msg in warnings):
            raise ValueError((path.name, warnings, other))
        pred.side = "prediction"
        results["renamed"].append(compare(ref, rc or {}, pred, pc or {}))
        for condition, data in results.items():
            print(row["id"], condition, *data[-1], sep=",")
    hits = sum(bool(m or r) for _, m, r in mutations)
    print(f"technique mutations: {hits}/{len(mutations)} flagged", file=sys.stderr)
    failed = hits != 247 or len(mutations) != 247
    for condition, data in results.items():
        flagged = sum(bool(m or r) for _, m, r in data)
        matched = sum(t for t, _, _ in data)
        print(f"{condition}: {flagged}/{len(data)} flagged, {matched} matched", file=sys.stderr)
        failed |= flagged != 0 or matched != 91
    return int(failed)


if __name__ == "__main__":
    sys.exit(main())
