#!/bin/sh
# Download the pinned MEI 5.1 schema and the Schematron toolchain, and check their sha256.
# They are not redistributed here. Run from anywhere:  sh schema/fetch_tools.sh
#   schema/mei-all.rng            MEI 5.1 RelaxNG (generated 2025-01-22)
#   tools/saxon-he-9.9.1-8.jar    Saxon-HE 9.9.1-8, Maven Central net.sf.saxon:Saxon-HE:9.9.1-8
#   tools/schxslt-1.10.1.jar      SchXslt 1.10.1, Maven Central name.dmaus.schxslt:schxslt:1.10.1 (unpacked next to it)
set -eu
cd "$(dirname "$0")/.."
if command -v shasum >/dev/null 2>&1; then SHA="shasum -a 256"; else SHA="sha256sum"; fi
fetch() {
  url=$1; out=$2; sum=$3
  mkdir -p "$(dirname "$out")"
  [ -f "$out" ] || curl -sSfL -o "$out" "$url"
  echo "$sum  $out" | $SHA -c -
}
fetch https://music-encoding.org/schema/5.1/mei-all.rng \
  schema/mei-all.rng 24f0d6e53eebdaf6e85f91f38fccc479bf91a200e15177d5284070cafd3b29bc
fetch https://repo1.maven.org/maven2/net/sf/saxon/Saxon-HE/9.9.1-8/Saxon-HE-9.9.1-8.jar \
  tools/saxon-he-9.9.1-8.jar 504ad5c71b55a3fd04c5609419b5e51d51b419f26628b4b6254c38766487abdf
fetch https://repo1.maven.org/maven2/name/dmaus/schxslt/schxslt/1.10.1/schxslt-1.10.1.jar \
  tools/schxslt-1.10.1.jar 4f4f21edab7b37f96ad59ae12a344d3510f1092ac46b6d81a4efa0120b73cb58
rm -rf tools/schxslt-1.10.1
mkdir -p tools/schxslt-1.10.1
(cd tools/schxslt-1.10.1 && unzip -q ../schxslt-1.10.1.jar)
echo "ok: schema/mei-all.rng, tools/saxon-he-9.9.1-8.jar, tools/schxslt-1.10.1/"
