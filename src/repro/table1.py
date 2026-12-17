"""Recompute the three cumulative columns of the technique coverage table from case_study.py output."""

import csv
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
GROUPS = {
    "Delete or relabel a mark": ("mark_drop", "mark_confuse"),
    "Move a mark": ("mark_retarget",),
    "Change a span": ("scope_drop", "scope_confuse", "scope_end_shift"),
    "Change a grace group": ("grace_drop", "grace_digit", "grace_retarget"),
    "Change a breath": ("gap_drop", "gap_shift"),
}
RELATIONS = ("rel_scope_fp_fn", "rel_grace_fp_fn", "rel_gap_fp_fn", "rel_attachment_fp_fn")
EXPECTED = [(95, 95, 95, 95), (0, 47, 47, 47), (0, 0, 68, 68),
            (0, 0, 16, 16), (0, 0, 21, 21), (95, 142, 247, 247)]


def main(path):
    with path.open(encoding="utf-8", newline="") as stream:
        rows = list(csv.DictReader(stream))
    families = Counter(row["family"] for row in rows)
    if families.pop("core_digit", 0) != 15 or set(families) != set(sum(GROUPS.values(), ())):
        raise ValueError("Unexpected controls or mutation families")
    cases = [row for row in rows if row["family"] != "core_digit"]
    by_group = []
    for families in GROUPS.values():
        trials = [r for r in cases if r["family"] in families]
        marks = targets = relations = 0
        for row in trials:
            types_changed = int(row["presence_fp_fn"]) > 0
            joint_changed = types_changed or int(row["joint_fp_fn"]) > 0
            marks += types_changed
            targets += joint_changed
            relations += joint_changed or any(int(row[key]) > 0 for key in RELATIONS)
        by_group.append((marks, targets, relations, len(trials)))
    by_group.append(tuple(map(sum, zip(*by_group))))
    baselines = tuple(sum(float(row[key]) > 0 for row in cases)
                      for key in ("eer_edits", "omr_ned_cost"))
    if by_group != EXPECTED or baselines != (0, 6):
        raise ValueError((by_group, baselines))
    output = csv.writer(sys.stdout, lineterminator="\n")
    output.writerow(["Change", "Mark counts by type", "+ Target note", "+ Relations"])
    for label, (*counts, n) in zip([*GROUPS, "Total"], by_group):
        output.writerow([label, *(f"{k}/{n}" for k in counts)])
    print(f"EER detected {baselines[0]}, OMR-NED detected {baselines[1]}", file=sys.stderr)


if __name__ == "__main__":
    main(Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "results/dizi_case/perturbations.csv")
