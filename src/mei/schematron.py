"""Full ISO Schematron validation against the rules embedded in the pinned MEI 5.1 mei-all.rng (docs/mei_profile.md §2).

  python src/mei/schematron.py --build          # extract the rules, compile them (once; cached by hash)
  python src/mei/schematron.py FILE.mei ...      # validate; exit 1 if any file has a failed assert
  python src/mei/schematron.py --info            # engine, versions and hashes as JSON
  python src/mei/schematron.py --profile [--build] [--info] [FILE ...]
                                                     # the same for the profile's own rules (jp-mei-0.3.sch)

Toolchain (local copies under tools/, not tracked; sha256 pinned below, the run refuses other files):
  Java (any 8+; the JVM version is recorded), Saxon-HE 9.9.1-8 (XSLT 2.0/3.0 processor),
  SchXslt 1.10.1 (ISO Schematron -> XSLT 2.0 compiler, Maven Central name.dmaus.schxslt:schxslt:1.10.1).

Steps:
  1. extract   every sch:ns and sch:pattern embedded in mei-all.rng, in document order, into one
               <sch:schema queryBinding="xslt2"> (tools/build/mei-all.sch). Nothing is added or removed;
               the count of patterns/rules/asserts/reports/lets is checked against the RNG.
  2. compile   Saxon runs SchXslt's xslt/2.0/pipeline-for-svrl.xsl on it (include, expand, compile) ->
               mei-all.sch.xsl.
  3. validate  Saxon runs the compiled stylesheet on each file -> SVRL. svrl:failed-assert and
               svrl:successful-report with role "warning"/"info" are warnings; every other one is an error.

This is a full run of all embedded rules, unlike the hand-written subset in validate.py (which stays as a second,
independent check).

Profile rules (added 2026-12-13, decisions.md D43): schema/jp-mei-0.3.sch is an ISO Schematron of the profile's
own conventions (docs/mei_profile.md), which RNG and MEI's embedded rules cannot see because they live in @type
tokens. It goes through the same toolchain: compiled once by SchXslt (build_profile, cached by the hashes of the .sch,
Saxon, SchXslt and the pipeline; BUILD/jp-mei-0.3.sch.xsl, stamp BUILD/build-profile.json) and run by Saxon on all
files at once (validate_many(paths, xsl=build_profile())). It needs neither the RNG nor the extracted MEI rules.
"""

import argparse
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TOOLS = ROOT / "tools"
RNG = ROOT / "schema" / "mei-all.rng"
RNG_SHA256 = "24f0d6e53eebdaf6e85f91f38fccc479bf91a200e15177d5284070cafd3b29bc"
SAXON = TOOLS / "saxon-he-9.9.1-8.jar"
SAXON_SHA256 = "504ad5c71b55a3fd04c5609419b5e51d51b419f26628b4b6254c38766487abdf"
SCHXSLT_JAR = TOOLS / "schxslt-1.10.1.jar"
SCHXSLT_SHA256 = "4f4f21edab7b37f96ad59ae12a344d3510f1092ac46b6d81a4efa0120b73cb58"
SCHXSLT_URL = "https://repo1.maven.org/maven2/name/dmaus/schxslt/schxslt/1.10.1/schxslt-1.10.1.jar"
SCHXSLT = TOOLS / "schxslt-1.10.1"                 # the jar unpacked
PIPELINE = SCHXSLT / "xslt" / "2.0" / "pipeline-for-svrl.xsl"
BUILD = TOOLS / "build"
PROFILE_SCH = ROOT / "schema" / "jp-mei-0.3.sch"   # the profile's own rules (tracked)
PROFILE_XSL = BUILD / "jp-mei-0.3.sch.xsl"
PROFILE_STAMP = BUILD / "build-profile.json"
SCH_NS = "http://purl.oclc.org/dsdl/schematron"
SVRL = "{http://purl.oclc.org/dsdl/svrl}"
WARN_ROLES = ("warning", "info")


def sha256(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def java_version():
    r = subprocess.run(["java", "-version"], capture_output=True, text=True)
    return (r.stderr or r.stdout).splitlines()[0] if r.returncode == 0 else None


def problems(profile=False):
    """Why the engine cannot run (empty list = ready). profile=True: for the profile rules, which need the .sch
    file instead of the RNG."""
    out = []
    if shutil.which("java") is None:
        out.append("java not found")
    if profile and not PROFILE_SCH.exists():
        out.append(f"missing {PROFILE_SCH.relative_to(ROOT)}")
    for p, h in (((SAXON, SAXON_SHA256), (SCHXSLT_JAR, SCHXSLT_SHA256)) if profile else
                 ((RNG, RNG_SHA256), (SAXON, SAXON_SHA256), (SCHXSLT_JAR, SCHXSLT_SHA256))):
        if not p.exists():
            out.append(f"missing {p.relative_to(ROOT)}")
        elif sha256(p) != h:
            out.append(f"{p.relative_to(ROOT)} does not match its pinned sha256")
    if SCHXSLT_JAR.exists() and not PIPELINE.exists():
        out.append(f"unpack {SCHXSLT_JAR.name} into {SCHXSLT.relative_to(ROOT)} (unzip)")
    return out


def counts(root):
    return {k: len(list(root.iter(f"{{{SCH_NS}}}{k}"))) for k in ("ns", "pattern", "rule", "assert", "report", "let")}


def extract():
    """mei-all.rng -> BUILD/mei-all.sch (all embedded sch:ns and sch:pattern, document order). Returns its path."""
    ET.register_namespace("sch", SCH_NS)
    rng = ET.parse(RNG).getroot()
    parent = {c: p for p in rng.iter() for c in p}
    top = [e for e in rng.iter() if e.tag in (f"{{{SCH_NS}}}ns", f"{{{SCH_NS}}}pattern")
           and not parent[e].tag.startswith(f"{{{SCH_NS}}}")]
    schema = ET.Element(f"{{{SCH_NS}}}schema", {"queryBinding": "xslt2"})
    ET.SubElement(schema, f"{{{SCH_NS}}}title").text = f"Schematron rules embedded in MEI 5.1 mei-all.rng (sha256 {RNG_SHA256[:12]})"
    for e in sorted(top, key=lambda e: e.tag != f"{{{SCH_NS}}}ns"):   # ns first (schema order), patterns after
        schema.append(e)
    if counts(schema) != counts(rng):
        raise RuntimeError(f"extraction lost rules: {counts(schema)} vs {counts(rng)}")
    BUILD.mkdir(parents=True, exist_ok=True)
    out = BUILD / "mei-all.sch"
    ET.ElementTree(schema).write(out, encoding="utf-8", xml_declaration=True)
    return out


def build(force=False):
    """Extract + compile, cached: BUILD/mei-all.sch.xsl is reused while the inputs' hashes are unchanged."""
    p = problems()
    if p:
        raise RuntimeError("; ".join(p))
    stamp = BUILD / "build.json"
    key = {"rng": RNG_SHA256, "saxon": SAXON_SHA256, "schxslt": SCHXSLT_SHA256, "pipeline": sha256(PIPELINE)}
    xsl = BUILD / "mei-all.sch.xsl"
    if not force and xsl.exists() and stamp.exists() and json.load(open(stamp)).get("key") == key:
        return xsl
    sch = extract()
    cmd = ["java", "-jar", str(SAXON), f"-s:{sch}", f"-xsl:{PIPELINE}", f"-o:{xsl}"]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError("SchXslt compile failed: " + r.stderr[-2000:])
    stamp.write_text(json.dumps({"key": key, "sch_sha256": sha256(sch), "xsl_sha256": sha256(xsl),
                                 "counts": counts(ET.parse(sch).getroot()), "java": java_version(),
                                 "command": " ".join(cmd).replace(str(ROOT) + "/", "")}, indent=1), encoding="utf-8")
    return xsl


def build_profile(force=False):
    """Compile the profile rules (PROFILE_SCH) once; PROFILE_XSL is reused while the hashes of the .sch, Saxon,
    SchXslt and the pipeline are unchanged. The stamp records the .sch and compiled XSLT sha256."""
    p = problems(profile=True)
    if p:
        raise RuntimeError("; ".join(p))
    key = {"sch": sha256(PROFILE_SCH), "saxon": SAXON_SHA256, "schxslt": SCHXSLT_SHA256, "pipeline": sha256(PIPELINE)}
    if not force and PROFILE_XSL.exists() and PROFILE_STAMP.exists() and \
            json.load(open(PROFILE_STAMP)).get("key") == key:
        return PROFILE_XSL
    BUILD.mkdir(parents=True, exist_ok=True)
    cmd = ["java", "-jar", str(SAXON), f"-s:{PROFILE_SCH}", f"-xsl:{PIPELINE}", f"-o:{PROFILE_XSL}"]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError("SchXslt compile of the profile rules failed: " + r.stderr[-2000:])
    PROFILE_STAMP.write_text(json.dumps({"key": key, "sch_sha256": key["sch"], "xsl_sha256": sha256(PROFILE_XSL),
                                         "counts": counts(ET.parse(PROFILE_SCH).getroot()), "java": java_version(),
                                         "command": " ".join(cmd).replace(str(ROOT) + "/", "")}, indent=1),
                             encoding="utf-8")
    return PROFILE_XSL


def profile_info():
    b = json.load(open(PROFILE_STAMP)) if PROFILE_STAMP.exists() else {}
    return {"engine": "Saxon-HE 9.9.1-8 + SchXslt 1.10.1 (xslt/2.0/pipeline-for-svrl.xsl), queryBinding xslt2",
            "java": java_version(), "sch": str(PROFILE_SCH.relative_to(ROOT)),
            "sch_sha256": sha256(PROFILE_SCH) if PROFILE_SCH.exists() else None,
            "compiled_from_sch_sha256": b.get("sch_sha256"), "compiled_xsl_sha256": b.get("xsl_sha256"),
            "counts": b.get("counts"), "saxon_sha256": SAXON_SHA256, "schxslt_sha256": SCHXSLT_SHA256,
            "pipeline_sha256": sha256(PIPELINE) if PIPELINE.exists() else None,
            "compile_command": b.get("command"), "problems": problems(profile=True)}


def info():
    b = json.load(open(BUILD / "build.json")) if (BUILD / "build.json").exists() else {}
    return {"engine": "Saxon-HE 9.9.1-8 + SchXslt 1.10.1 (xslt/2.0/pipeline-for-svrl.xsl), queryBinding xslt2",
            "java": java_version(), "rng_sha256": RNG_SHA256, "saxon_sha256": SAXON_SHA256,
            "schxslt_sha256": SCHXSLT_SHA256, "schxslt_url": SCHXSLT_URL, "extracted": b.get("counts"),
            "sch_sha256": b.get("sch_sha256"), "compiled_xsl_sha256": b.get("xsl_sha256"),
            "compile_command": b.get("command"), "problems": problems()}


def parse_svrl(text):
    """(errors, warnings, fired rule count) from SVRL text."""
    root = ET.fromstring(text)
    errs, warns = [], []
    for e in root:
        if e.tag in (SVRL + "failed-assert", SVRL + "successful-report"):
            msg = " ".join("".join(e.find(SVRL + "text").itertext()).split()) if e.find(SVRL + "text") is not None else ""
            item = f"{e.get('location')}: {msg} [{e.get('test')}]"
            (warns if e.get("role") in WARN_ROLES else errs).append(item)
    fired = sum(1 for e in root if e.tag == SVRL + "fired-rule")
    return errs, warns, fired


def failed_ids(text):
    """@id of every failed assert / successful report in SVRL text (None for one without an id)."""
    return [e.get("id") for e in ET.fromstring(text) if e.tag in (SVRL + "failed-assert", SVRL + "successful-report")]


def validate_many(paths, svrl_dir=None, svrl_names=None, xsl=None):
    """{path: {"errors": [...], "warnings": [...], "fired_rules": n, "failed_ids": [...]}} for MEI files, one Saxon
    run for all of them. If svrl_dir is given, each file's SVRL report is kept there, named by svrl_names[path]
    (default <stem>.svrl). xsl: a compiled Schematron (default: MEI's embedded rules, build())."""
    paths = [Path(p) for p in paths]
    xsl = xsl or build()
    with tempfile.TemporaryDirectory() as d:
        src, out = Path(d) / "in", Path(d) / "out"
        src.mkdir()
        out.mkdir()
        names = {}
        for k, p in enumerate(paths):
            n = f"f{k:04d}.xml"
            shutil.copyfile(p, src / n)
            names[n] = p
        r = subprocess.run(["java", "-jar", str(SAXON), f"-s:{src}", f"-xsl:{xsl}", f"-o:{out}"],
                           capture_output=True, text=True)
        res = {}
        for n, p in names.items():
            f = out / n
            if not f.exists():
                res[str(p)] = {"errors": [f"no SVRL produced (saxon exit {r.returncode}): {r.stderr[-500:]}"],
                               "warnings": [], "fired_rules": 0, "failed_ids": []}
                continue
            text = f.read_text(encoding="utf-8")
            if svrl_dir is not None:
                Path(svrl_dir).mkdir(parents=True, exist_ok=True)
                name = (svrl_names or {}).get(str(p)) or f"{p.stem}.svrl"
                (Path(svrl_dir) / name).write_text(text, encoding="utf-8")
            errs, warns, fired = parse_svrl(text)
            res[str(p)] = {"errors": errs, "warnings": warns, "fired_rules": fired, "failed_ids": failed_ids(text)}
    return res


def validate_full(path):
    """Full Schematron for one file: (errors, warnings). If the engine cannot run, one error says why: an
    unavailable engine is never reported as a pass."""
    p = problems()
    if p:
        return [f"full Schematron engine unavailable: {'; '.join(p)}"], []
    r = validate_many([path])[str(Path(path))]
    return r["errors"], r["warnings"]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("files", nargs="*")
    ap.add_argument("--build", action="store_true")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--info", action="store_true")
    ap.add_argument("--profile", action="store_true", help="use the profile rules (jp-mei-0.3.sch), not MEI's")
    a = ap.parse_args()
    if a.build:
        print(build_profile(force=a.force) if a.profile else build(force=a.force))
    if a.info:
        print(json.dumps(profile_info() if a.profile else info(), indent=1))
    failed = False
    if a.files:
        for f, r in validate_many(a.files, xsl=build_profile() if a.profile else None).items():
            failed |= bool(r["errors"])
            print(f"{'valid' if not r['errors'] else 'INVALID'}  {f}  ({r['fired_rules']} rule contexts fired, "
                  f"{len(r['warnings'])} warnings)")
            for e in r["errors"]:
                print("   error:", e)
            for w in r["warnings"]:
                print("   warning:", w)
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
