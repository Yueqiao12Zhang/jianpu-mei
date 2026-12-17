"""Count image boxes and source tokens changed by the MEI export, per box rather than per record.

    .venv/bin/python -B revision/box_counts.py [results/roundtrip/roundtrip_rows.csv]

Read-only. Fixtures are excluded, as in the manuscript. results/roundtrip counts changed records: one
grace-group record (madi_p0135, g1) holds two boxes, so 611 records contain 612 boxes.
"""
import csv
import json
import math
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
path = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "results/roundtrip/roundtrip_rows.csv"
boxes, records, tokens = Counter(), Counter(), Counter()
with path.open(encoding="utf-8", newline="") as stream:
    for row in csv.DictReader(stream):
        if row["group"] == "fixtures":
            continue
        field = row["field"]
        if field in ("anchor.src", "mark.src") and row["orig"] != row["back"]:
            tokens[row["group"], field] += 1
        if not field.endswith("bbox"):
            continue
        orig, back = json.loads(row["orig"]), json.loads(row["back"])
        if field == "anchor.bbox":
            orig, back = [orig], [back]
        assert len(orig) == len(back)
        changed = 0
        for a, b in zip(orig, back):
            if a == b:
                continue
            assert b == [math.floor(a[0]), math.floor(a[1]), math.ceil(a[2]), math.ceil(a[3])], row
            changed += 1
        boxes[row["group"], field] += changed
        records[row["group"], field] += changed > 0
for key in sorted(boxes):
    print(*key, f"{boxes[key]} boxes in {records[key]} records", sep=",")
print(f"boxes rounded outward: {sum(boxes.values())} in {sum(records.values())} records")
for key in sorted(tokens):
    print(*key, tokens[key], sep=",")
print(f"source tokens omitted: {sum(tokens.values())}")
assert (sum(boxes.values()), sum(records.values()), sum(tokens.values())) == (612, 611, 515)
