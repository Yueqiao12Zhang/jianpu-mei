"""Read-only consistency test for jp-mei/0.3. Python 3.11+.

Usage: python3 check_durations.py /path/to/release
Checks main notes and rests directly in the 45 MEI files. The program
reports disagreements rather than repairing data or interpreting scans.
"""
from collections import Counter
from fractions import Fraction
from pathlib import Path
import sys
import xml.etree.ElementTree as ET

ns = "{http://www.music-encoding.org/ns/mei}"
id_key = "{http://www.w3.org/XML/1998/namespace}id"


def records(element):
    if element.tag == ns + "graceGrp":
        return
    if element.tag in (ns + "note", ns + "rest"):
        yield element
    for child in element:
        yield from records(child)


def dot_factor(n):
    return 2 - Fraction(1, 2**n)


def value(element, key):
    prefix = "jp." + key + "."
    found = [t[len(prefix):] for t in element.get("type", "").split()
             if t.startswith(prefix)]
    if len(found) != 1 or not found[0].isdigit():
        raise ValueError(f"Expected one numeric {prefix} token at {element.get(id_key)}")
    return int(found[0])


def compare(root):
    total = Counter()
    for group, expected in (("dizi15", 15), ("gt30", 30)):
        files = sorted((root / "encodings" / group).glob("*.mei"))
        if len(files) != expected:
            raise ValueError(f"{group} contains {len(files)} files, expected {expected}")
        for path in files:
            total["files"] += 1
            for element in records(ET.parse(path).getroot()):
                total["records"] += 1
                total[group] += 1
                printed = (Fraction(1, 2**value(element, "ul")) *
                           dot_factor(value(element, "aug")) + value(element, "dash"))
                encoded = Fraction(4, int(element.attrib["dur"])) * dot_factor(int(element.get("dots", "0")))
                if printed != encoded:
                    total["disagreements"] += 1
                    print(f"{group}/{path.name} #{element.attrib[id_key]}: "
                          f"from profile counts = {printed}, from dur/dots = {encoded} (quarter notes)")
    print(f"{total['files']} files, {total['records']} main notes and rests "
          f"({total['dizi15']} dizi, {total['gt30']} references), "
          f"{total['disagreements']} disagreement(s)")
    return total


if __name__ == "__main__":
    compare(Path(sys.argv[1] if len(sys.argv) > 1 else "."))
