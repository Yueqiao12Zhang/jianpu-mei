<?xml version="1.0" encoding="UTF-8"?>
<!--
  Profile Schematron for jp-mei/0.3 (docs/mei_profile.md). Fourth validation layer "sch_profile" of
  scripts/mei/validate.py (decisions.md D43, 2026-12-13).

  RNG and the Schematron embedded in MEI 5.1 accept any @type token, so passing them shows that a file is valid MEI,
  not that it follows the profile. These rules check the profile's own conventions. Each rule names the section of
  docs/mei_profile.md that states the convention; nothing here goes beyond what that document and the writer
  (jianpu_eval/jner/mei.py: to_mei, anchor_element, grace_group, attach, relation_element, text_annot) say.
  What MEI's own Schematron already checks (every @startid/@endid/@plist/@facs names an xml:id, @dots needs @dur,
  staffDef needs @lines, a graceGrp holds at least one note) is not repeated here.

  Only jp-mei/0.3 files: jp-mei/0.1 and 0.2 files are not checked (P8 asks for the 0.3 label).

  Every assert message starts with its rule ("P1: ..."); the self-test of validate.py relies on that.
  "Anchor" = a note or rest that is not inside a graceGrp. "Grace note" = a note inside a graceGrp.
-->
<sch:schema xmlns:sch="http://purl.oclc.org/dsdl/schematron" queryBinding="xslt2">
  <sch:title>jp-mei/0.3 profile rules (docs/mei_profile.md)</sch:title>
  <sch:ns prefix="mei" uri="http://www.music-encoding.org/ns/mei"/>
  <sch:ns prefix="xml" uri="http://www.w3.org/XML/1998/namespace"/>

  <!-- writer: model.ACCIDENTALS, mei.BARS values -->
  <sch:let name="ACC" value="('none', 'sharp', 'flat', 'natural', 'double-sharp', 'double-flat')"/>
  <sch:let name="BARVALUES" value="('single', 'dbl', 'end', 'rptstart', 'rptend', 'rptboth')"/>
  <sch:let name="LETTERS" value="'cdefgab'"/>

  <!-- P1. Anchor tokens. §3 field map (octave_up, octave_down, accidental, underline, aug_dots, dashes as
       jp.up.N jp.down.N jp.acc.X jp.ul.N jp.aug.N jp.dash.N) and §3 "A null written field is written as
       jp.<key>.null". The only other token the writer puts on an anchor is jp.digit.null, and only on a rest
       (anchor_element; on a note the digit is @deg, see P3). -->
  <sch:pattern id="P1">
    <sch:rule context="mei:note[not(ancestor::mei:graceGrp)] | mei:rest[not(ancestor::mei:graceGrp)]">
      <sch:let name="t" value="tokenize(normalize-space(@type), ' ')"/>
      <sch:assert id="P1-one-each"
        test="every $k in ('up', 'down', 'acc', 'ul', 'aug', 'dash') satisfies count($t[starts-with(., concat('jp.', $k, '.'))]) = 1"
        >P1: anchor <sch:value-of select="@xml:id"/> must have exactly one token each of jp.up, jp.down, jp.acc, jp.ul, jp.aug, jp.dash (found <sch:value-of select="string-join(for $k in ('up', 'down', 'acc', 'ul', 'aug', 'dash') return concat($k, '=', count($t[starts-with(., concat('jp.', $k, '.'))])), ' ')"/>)</sch:assert>
      <sch:assert id="P1-count-value"
        test="every $x in $t[matches(., '^jp\.(up|down|ul|aug|dash)\.')] satisfies matches($x, '^jp\.(up|down|ul|aug|dash)\.([0-9]+|null)$')"
        >P1: anchor <sch:value-of select="@xml:id"/>: jp.up/down/ul/aug/dash take a non-negative integer or null (@type="<sch:value-of select="@type"/>")</sch:assert>
      <sch:assert id="P1-acc-value"
        test="every $x in $t[starts-with(., 'jp.acc.')] satisfies substring-after($x, 'jp.acc.') = ($ACC, 'null')"
        >P1: anchor <sch:value-of select="@xml:id"/>: jp.acc takes none, sharp, flat, natural, double-sharp, double-flat or null (@type="<sch:value-of select="@type"/>")</sch:assert>
      <sch:assert id="P1-other-tokens"
        test="every $x in $t satisfies (matches($x, '^jp\.(up|down|acc|ul|aug|dash)\.') or $x = 'jp.digit.null')"
        >P1: anchor <sch:value-of select="@xml:id"/>: tokens other than jp.up/down/acc/ul/aug/dash and jp.digit.null are not written on anchors (@type="<sch:value-of select="@type"/>")</sch:assert>
      <sch:assert id="P1-digit-null"
        test="count($t[. = 'jp.digit.null']) le (if (self::mei:rest) then 1 else 0)"
        >P1: anchor <sch:value-of select="@xml:id"/>: jp.digit.null is written at most once, and only on a rest (a note's digit is @deg)</sch:assert>
    </sch:rule>
  </sch:pattern>

  <!-- P2. Grace notes. §4 grace row: one <note @deg @type="jp.up.N jp.down.N jp.acc.X jp.ul.N" [@facs]> per grace
       note; "Grace notes have no derived pitch or duration". §3 "A null written field is written as
       jp.<key>.null": grace_group writes jp.digit.null instead of @deg when the digit is null, so a grace note has
       exactly one of the two (the reader cannot read a grace note with neither). -->
  <sch:pattern id="P2">
    <sch:rule context="mei:graceGrp//mei:note">
      <sch:let name="t" value="tokenize(normalize-space(@type), ' ')"/>
      <sch:assert id="P2-one-each"
        test="every $k in ('up', 'down', 'acc', 'ul') satisfies count($t[starts-with(., concat('jp.', $k, '.'))]) = 1"
        >P2: grace note <sch:value-of select="@xml:id"/> must have exactly one token each of jp.up, jp.down, jp.acc, jp.ul (found <sch:value-of select="string-join(for $k in ('up', 'down', 'acc', 'ul') return concat($k, '=', count($t[starts-with(., concat('jp.', $k, '.'))])), ' ')"/>)</sch:assert>
      <sch:assert id="P2-no-aug-dash" test="not($t[matches(., '^jp\.(aug|dash)\.')])"
        >P2: grace note <sch:value-of select="@xml:id"/> has no jp.aug or jp.dash token (@type="<sch:value-of select="@type"/>")</sch:assert>
      <sch:assert id="P2-count-value"
        test="every $x in $t[matches(., '^jp\.(up|down|ul)\.')] satisfies matches($x, '^jp\.(up|down|ul)\.([0-9]+|null)$')"
        >P2: grace note <sch:value-of select="@xml:id"/>: jp.up/down/ul take a non-negative integer or null (@type="<sch:value-of select="@type"/>")</sch:assert>
      <sch:assert id="P2-acc-value"
        test="every $x in $t[starts-with(., 'jp.acc.')] satisfies substring-after($x, 'jp.acc.') = ($ACC, 'null')"
        >P2: grace note <sch:value-of select="@xml:id"/>: jp.acc takes none, sharp, flat, natural, double-sharp, double-flat or null (@type="<sch:value-of select="@type"/>")</sch:assert>
      <sch:assert id="P2-other-tokens"
        test="every $x in $t satisfies (matches($x, '^jp\.(up|down|acc|ul|aug|dash)\.') or $x = 'jp.digit.null')"
        >P2: grace note <sch:value-of select="@xml:id"/>: tokens other than jp.up/down/acc/ul and jp.digit.null are not written on grace notes (@type="<sch:value-of select="@type"/>")</sch:assert>
      <sch:assert id="P2-digit" test="count(@deg) + count($t[. = 'jp.digit.null']) = 1"
        >P2: grace note <sch:value-of select="@xml:id"/> has either @deg or the token jp.digit.null, exactly one of them</sch:assert>
      <sch:assert id="P2-no-derived" test="not(@pname or @oct or @accid.ges or @dur or @dots)"
        >P2: grace note <sch:value-of select="@xml:id"/> has no derived pitch or duration (@pname, @oct, @accid.ges, @dur, @dots)</sch:assert>
    </sch:rule>
  </sch:pattern>

  <!-- P3. @deg. §3 field map: digit = note/@deg (1-7, no alteration suffix); rest: implied 0. §3.2: @deg holds the
       printed digit, not an analysis. Not checkable: an anchor note whose digit is null is written with neither
       @deg nor a token (anchor_element), so a missing @deg cannot be told from a null digit. -->
  <sch:pattern id="P3">
    <sch:rule context="mei:note[@deg]">
      <sch:assert id="P3-deg" test="matches(@deg, '^[1-7]$')"
        >P3: note <sch:value-of select="@xml:id"/>: @deg="<sch:value-of select="@deg"/>" must be a single digit 1-7, without direction or alteration</sch:assert>
    </sch:rule>
    <sch:rule context="mei:rest">
      <sch:assert id="P3-rest" test="not(@deg)"
        >P3: rest <sch:value-of select="@xml:id"/> has no @deg (a rest's digit 0 is implied)</sch:assert>
    </sch:rule>
  </sch:pattern>

  <!-- P4. §3.1: MEI's written @accid is never used on notes (the printed sign is jp.acc.*, the sounding result
       @accid.ges). An <accid> child carrying @accid would be the same written accidental. -->
  <sch:pattern id="P4">
    <sch:rule context="mei:note">
      <sch:assert id="P4-accid" test="not(@accid) and not(.//mei:accid[@accid])"
        >P4: note <sch:value-of select="@xml:id"/> has a written @accid; the profile keeps the printed sign in jp.acc.* and the sounding one in @accid.ges</sch:assert>
    </sch:rule>
  </sch:pattern>

  <!-- P5. Derived pitch of an anchor note. §3 field map: rel = @pname @oct @accid.ges, spelled on the digit's
       letter; §3.1: @accid.ges is always written (n included) when rel is known; §3: a derived value that cannot be
       written (no tonic, no digit, ...) is left out. So the three come together; when present, the note has @deg,
       the file has a 1=X (keySig/@pname), and @pname is the letter of degree @deg above the tonic's letter. -->
  <sch:pattern id="P5">
    <sch:rule context="mei:note[not(ancestor::mei:graceGrp)]">
      <sch:let name="tonic" value="(//mei:keySig/@pname)[1]"/>
      <sch:assert id="P5-all-or-none" test="count((@pname, @oct, @accid.ges)) = (0, 3)"
        >P5: note <sch:value-of select="@xml:id"/>: @pname, @oct and @accid.ges are written together or not at all</sch:assert>
      <sch:assert id="P5-needs-deg-tonic" test="not(@pname) or (@deg and exists($tonic))"
        >P5: note <sch:value-of select="@xml:id"/> has a derived pitch but no @deg or no keySig/@pname (1=X); the writer leaves the pitch out then</sch:assert>
      <sch:assert id="P5-letter"
        test="if (@pname and matches(string(@deg), '^[1-7]$') and exists($tonic)) then @pname = substring($LETTERS, (string-length(substring-before($LETTERS, $tonic)) + number(@deg) - 1) mod 7 + 1, 1) else true()"
        >P5: note <sch:value-of select="@xml:id"/>: @pname="<sch:value-of select="@pname"/>" is not the letter of degree <sch:value-of select="@deg"/> in 1=<sch:value-of select="$tonic"/></sch:assert>
    </sch:rule>
  </sch:pattern>

  <!-- P6. §2 schema facts and §3 field map: staffDef lines="1" lines.visible="false" (jianpu has no staff);
       1=X is keySig @pname @accid, no @sig (§3, §3.2). Presence of staffDef/@lines is MEI's own rule. -->
  <sch:pattern id="P6">
    <sch:rule context="mei:staffDef">
      <sch:assert id="P6-lines" test="not(@lines) or @lines = '1'"
        >P6: staffDef has @lines="<sch:value-of select="@lines"/>"; the profile writes lines="1"</sch:assert>
      <sch:assert id="P6-invisible" test="@lines.visible = 'false'"
        >P6: staffDef needs lines.visible="false"</sch:assert>
    </sch:rule>
    <sch:rule context="mei:keySig">
      <sch:assert id="P6-no-sig" test="not(@sig)"
        >P6: keySig stands for the printed 1=X and has no @sig</sch:assert>
    </sch:rule>
  </sch:pattern>

  <!-- P7. Bar lines. §3 field map: start_barline = first measure/@left, end_barline = last measure/@right,
       boundaries = measure/@right; the values are the writer's BARS map. A bar-line type outside it is not
       written (§3, warning). The reader takes @left from the first measure only. -->
  <sch:pattern id="P7">
    <sch:rule context="mei:measure">
      <sch:assert id="P7-values" test="every $v in (@left, @right) satisfies $v = $BARVALUES"
        >P7: measure @left/@right must be one of single, dbl, end, rptstart, rptend, rptboth (left="<sch:value-of select="@left"/>" right="<sch:value-of select="@right"/>")</sch:assert>
      <sch:assert id="P7-left-first" test="not(@left) or not(preceding::mei:measure)"
        >P7: only the first measure carries @left (the start bar line)</sch:assert>
    </sch:rule>
  </sch:pattern>

  <!-- P8. Grace groups and the profile label. §4 grace row and §4.2: <graceGrp xml:id @attach @grace="unknown"
       @type="jp.mark.<type>"> placed next to its main note in the layer: side before = just before it,
       attach="post"; side after = just after it, attach="pre"; one <note> per grace note; an unclear wrapper when
       cert is not high. So the nearest note or rest after (post) / before (pre) the group in its layer is the main
       note, and it is a note. §4.2 and the status lines: the profile name is in the extMeta JSON; this file
       checks jp-mei/0.3 only. XPath 2.0 cannot parse JSON: the test follows the writer, which writes
       {"profile": "jp-mei/0.3", ...} with the profile as the first key. -->
  <sch:pattern id="P8">
    <sch:rule context="mei:graceGrp">
      <sch:let name="t" value="tokenize(normalize-space(@type), ' ')"/>
      <sch:let name="box" value="if (parent::mei:unclear) then .. else ."/>
      <sch:let name="main" value="if (@attach = 'post') then $box/following-sibling::*[self::mei:note or self::mei:rest][1] else if (@attach = 'pre') then $box/preceding-sibling::*[self::mei:note or self::mei:rest][1] else ()"/>
      <sch:assert id="P8-grace" test="@grace = 'unknown'"
        >P8: graceGrp <sch:value-of select="@xml:id"/> has grace="<sch:value-of select="@grace"/>"; the profile writes grace="unknown"</sch:assert>
      <sch:assert id="P8-attach" test="@attach = ('pre', 'post')"
        >P8: graceGrp <sch:value-of select="@xml:id"/> has attach="<sch:value-of select="@attach"/>"; the profile writes pre or post</sch:assert>
      <sch:assert id="P8-type" test="count($t) = 1 and starts-with($t[1], 'jp.mark.')"
        >P8: graceGrp <sch:value-of select="@xml:id"/>: @type is exactly one token jp.mark.&lt;type&gt; (@type="<sch:value-of select="@type"/>")</sch:assert>
      <sch:assert id="P8-children" test="not(*[not(self::mei:note)])"
        >P8: graceGrp <sch:value-of select="@xml:id"/> holds only grace notes (note elements)</sch:assert>
      <sch:assert id="P8-in-layer" test="exists($box/parent::mei:layer)"
        >P8: graceGrp <sch:value-of select="@xml:id"/> (or its unclear wrapper) is a child of a layer, next to its main note</sch:assert>
      <sch:assert id="P8-main-note" test="if (@attach = ('pre', 'post')) then exists($main[self::mei:note]) else true()"
        >P8: graceGrp <sch:value-of select="@xml:id"/> attach="<sch:value-of select="@attach"/>": the nearest note or rest <sch:value-of select="if (@attach = 'post') then 'after' else 'before'"/> it in the layer must be its main note, a note (found: <sch:value-of select="if (exists($main)) then concat(local-name($main), ' ', $main/@xml:id) else 'none'"/>)</sch:assert>
    </sch:rule>
    <sch:rule context="mei:meiHead">
      <sch:assert id="P8-profile"
        test="count(mei:extMeta) = 1 and matches(string(mei:extMeta), '^\s*\{\s*&quot;profile&quot;\s*:\s*&quot;jp-mei/0\.3&quot;\s*[,}]')"
        >P8: meiHead/extMeta must hold the JSON object of a jp-mei/0.3 file ({"profile": "jp-mei/0.3", ...})</sch:assert>
    </sch:rule>
  </sch:pattern>

  <!-- P9. Roles of annot (and the gap form of breath). Each annot has exactly one role, decided by its tokens:
       - §4 "any other type": <annot plist="#target" type="jp.mark.<type> jp.target.single">, one target;
       - §4 "target null": <annot type="jp.mark.<type> jp.target.unknown"> in fileDesc/notesStmt, no position;
       - §4 gap mark, other types: <annot plist="#after" type="jp.mark.<type> jp.gap.after [jp.bar.before|after]">
         (relation_element writes @plist, not @startid; the reader prefers @startid if both are there);
       - §4 scope, other type: <annot @startid @endid type="jp.scope.<type>">;
       - §4.1 annotation text: <annot type="jp.text.note|jp.text.basis" plist="#owner"> (one #id) or
         <annot type="jp.text.header"> (no owner) in notesStmt; text is element content, never empty (empty text
         writes nothing); the annot has no xml:id.
       Gap marks of type breath are <breath @startid type="jp.gap.after [jp.bar.before|after]"> (§4 gap row); a
       breath printed on a note is <breath @startid> without @type (§4 table). Breath is placed by @startid, not
       @tstamp (§4, last paragraph). -->
  <sch:pattern id="P9">
    <sch:rule context="mei:annot[tokenize(normalize-space(@type), ' ') = ('jp.text.note', 'jp.text.basis')]">
      <sch:let name="t" value="tokenize(normalize-space(@type), ' ')"/>
      <sch:assert id="P9-text-tokens" test="count($t) = 1"
        >P9: text annot: @type is the single token jp.text.note or jp.text.basis (@type="<sch:value-of select="@type"/>")</sch:assert>
      <sch:assert id="P9-text-place" test="exists(ancestor::mei:notesStmt)"
        >P9: text annot (<sch:value-of select="@type"/> <sch:value-of select="@plist"/>) must be in fileDesc/notesStmt</sch:assert>
      <sch:assert id="P9-text-owner" test="count(tokenize(normalize-space(@plist), ' ')) = 1"
        >P9: text annot (<sch:value-of select="@type"/>) names exactly one owner in @plist (plist="<sch:value-of select="@plist"/>")</sch:assert>
      <sch:assert id="P9-text-noid" test="not(@xml:id)"
        >P9: text annot (<sch:value-of select="@type"/> <sch:value-of select="@plist"/>) has no xml:id</sch:assert>
      <sch:assert id="P9-text-nonempty" test="string-length(string(.)) gt 0"
        >P9: text annot (<sch:value-of select="@type"/> <sch:value-of select="@plist"/>) has no text; empty text is not written</sch:assert>
    </sch:rule>
    <sch:rule context="mei:annot[tokenize(normalize-space(@type), ' ') = 'jp.text.header']">
      <sch:let name="t" value="tokenize(normalize-space(@type), ' ')"/>
      <sch:assert id="P9-header-tokens" test="count($t) = 1"
        >P9: header annot: @type is the single token jp.text.header (@type="<sch:value-of select="@type"/>")</sch:assert>
      <sch:assert id="P9-header-place" test="exists(ancestor::mei:notesStmt)"
        >P9: header annot must be in fileDesc/notesStmt</sch:assert>
      <sch:assert id="P9-header-noowner" test="not(@plist)"
        >P9: header annot has no @plist (it belongs to the excerpt)</sch:assert>
      <sch:assert id="P9-header-noid" test="not(@xml:id)"
        >P9: header annot has no xml:id</sch:assert>
      <sch:assert id="P9-header-nonempty" test="string-length(string(.)) gt 0"
        >P9: header annot has no text; empty text is not written</sch:assert>
    </sch:rule>
    <sch:rule context="mei:annot[tokenize(normalize-space(@type), ' ') = 'jp.target.single']">
      <sch:let name="t" value="tokenize(normalize-space(@type), ' ')"/>
      <sch:assert id="P9-single-tokens" test="count($t) = 2 and count($t[starts-with(., 'jp.mark.')]) = 1"
        >P9: annot <sch:value-of select="@xml:id"/>: a single-target mark has the tokens jp.mark.&lt;type&gt; jp.target.single and nothing else (@type="<sch:value-of select="@type"/>")</sch:assert>
      <sch:assert id="P9-single-plist" test="count(tokenize(normalize-space(@plist), ' ')) = 1"
        >P9: annot <sch:value-of select="@xml:id"/>: a single-target mark names exactly one target in @plist (plist="<sch:value-of select="@plist"/>")</sch:assert>
    </sch:rule>
    <sch:rule context="mei:annot[tokenize(normalize-space(@type), ' ') = 'jp.target.unknown']">
      <sch:let name="t" value="tokenize(normalize-space(@type), ' ')"/>
      <sch:assert id="P9-unknown-tokens" test="count($t) = 2 and count($t[starts-with(., 'jp.mark.')]) = 1"
        >P9: annot <sch:value-of select="@xml:id"/>: a mark with unknown target has the tokens jp.mark.&lt;type&gt; jp.target.unknown and nothing else (@type="<sch:value-of select="@type"/>")</sch:assert>
      <sch:assert id="P9-unknown-place" test="exists(ancestor::mei:notesStmt)"
        >P9: annot <sch:value-of select="@xml:id"/>: a mark with unknown target is in fileDesc/notesStmt</sch:assert>
      <sch:assert id="P9-unknown-noref" test="not(@plist or @startid)"
        >P9: annot <sch:value-of select="@xml:id"/>: a mark with unknown target has no @plist and no @startid</sch:assert>
    </sch:rule>
    <sch:rule context="mei:annot[tokenize(normalize-space(@type), ' ') = 'jp.gap.after']">
      <sch:let name="t" value="tokenize(normalize-space(@type), ' ')"/>
      <sch:let name="bars" value="count($t[. = ('jp.bar.before', 'jp.bar.after')])"/>
      <sch:assert id="P9-gap-tokens" test="count($t[starts-with(., 'jp.mark.')]) = 1 and $bars le 1 and count($t) = 2 + $bars"
        >P9: annot <sch:value-of select="@xml:id"/>: a gap mark has the tokens jp.mark.&lt;type&gt; jp.gap.after and at most one of jp.bar.before, jp.bar.after (@type="<sch:value-of select="@type"/>")</sch:assert>
      <sch:assert id="P9-gap-plist" test="count(tokenize(normalize-space(@plist), ' ')) = 1 and not(@startid)"
        >P9: annot <sch:value-of select="@xml:id"/>: a gap mark annot names its place in @plist (one id) and has no @startid</sch:assert>
    </sch:rule>
    <sch:rule context="mei:annot[some $x in tokenize(normalize-space(@type), ' ') satisfies starts-with($x, 'jp.scope.')]">
      <sch:let name="t" value="tokenize(normalize-space(@type), ' ')"/>
      <sch:assert id="P9-scope-tokens" test="count($t) = 1"
        >P9: annot <sch:value-of select="@xml:id"/>: a scope has the single token jp.scope.&lt;type&gt; (@type="<sch:value-of select="@type"/>")</sch:assert>
      <sch:assert id="P9-scope-ends" test="@startid and @endid and not(@plist)"
        >P9: annot <sch:value-of select="@xml:id"/>: a scope has @startid and @endid and no @plist</sch:assert>
    </sch:rule>
    <sch:rule context="mei:annot">
      <sch:assert id="P9-role" test="false()"
        >P9: annot <sch:value-of select="@xml:id"/> (@type="<sch:value-of select="@type"/>") has none of the profile's roles (jp.target.single, jp.target.unknown, jp.gap.after, jp.scope.*, jp.text.note/basis/header)</sch:assert>
    </sch:rule>
    <sch:rule context="mei:breath">
      <sch:let name="t" value="tokenize(normalize-space(@type), ' ')"/>
      <sch:let name="bars" value="count($t[. = ('jp.bar.before', 'jp.bar.after')])"/>
      <sch:assert id="P9-breath-tokens" test="empty($t) or ($t = 'jp.gap.after' and $bars le 1 and count($t) = 1 + $bars)"
        >P9: breath <sch:value-of select="@xml:id"/>: @type is absent (on a note) or jp.gap.after with at most one of jp.bar.before, jp.bar.after (@type="<sch:value-of select="@type"/>")</sch:assert>
      <sch:assert id="P9-breath-startid" test="@startid"
        >P9: breath <sch:value-of select="@xml:id"/> is placed by @startid</sch:assert>
    </sch:rule>
  </sch:pattern>

  <!-- P10. §4 table: prall = <mordent form="upper" @startid type="jp.mark.prall">; it is the only W type written as
       a mordent, and the reader reads a mordent only through its jp.mark token. -->
  <sch:pattern id="P10">
    <sch:rule context="mei:mordent">
      <sch:assert id="P10-type" test="normalize-space(@type) = 'jp.mark.prall'"
        >P10: mordent <sch:value-of select="@xml:id"/> has @type="jp.mark.prall" (found "<sch:value-of select="@type"/>")</sch:assert>
      <sch:assert id="P10-form" test="@form = 'upper'"
        >P10: mordent <sch:value-of select="@xml:id"/> (prall) has form="upper"</sch:assert>
    </sch:rule>
  </sch:pattern>

  <!-- P11. Token form and place. §3 "@type tokens jp.<key>.<value>"; keys the writer uses: up, down, acc, ul, aug,
       dash, digit (§3), mark, target, scope, gap, bar (§4), text (§4.1). The tables of §3 and §4 put them only on
       note, rest, graceGrp, mordent, annot and breath. -->
  <sch:pattern id="P11">
    <sch:rule context="*[@type]">
      <sch:let name="jp" value="tokenize(normalize-space(@type), ' ')[starts-with(., 'jp.')]"/>
      <sch:assert id="P11-form"
        test="every $x in $jp satisfies matches($x, '^jp\.(up|down|acc|ul|aug|dash|digit|mark|scope|target|gap|bar|text)\.\S+$')"
        >P11: <sch:value-of select="local-name()"/> <sch:value-of select="@xml:id"/>: token(s) <sch:value-of select="string-join($jp[not(matches(., '^jp\.(up|down|acc|ul|aug|dash|digit|mark|scope|target|gap|bar|text)\.\S+$'))], ' ')"/> not of the form jp.&lt;key&gt;.&lt;value&gt; with a profile key</sch:assert>
      <sch:assert id="P11-place"
        test="empty($jp) or self::mei:note or self::mei:rest or self::mei:graceGrp or self::mei:mordent or self::mei:annot or self::mei:breath"
        >P11: <sch:value-of select="local-name()"/> <sch:value-of select="@xml:id"/> carries jp.* tokens; the profile writes them only on note, rest, graceGrp, mordent, annot and breath</sch:assert>
    </sch:rule>
  </sch:pattern>

  <!-- P12. Ids. §3 field map: anchor id = @xml:id. §4: the relation id is on the slur / tie / breath / annot /
       choice / graceGrp element; a scope endpoint may be a grace note's xml:id. §4.1: text annots get no id "so
       nothing can collide with anchor, mark or relation ids", i.e. those are xml:ids. So every anchor, grace note,
       mark element and relation element has an xml:id (text annots: P9). -->
  <sch:pattern id="P12">
    <sch:rule context="mei:note | mei:rest | mei:graceGrp | mei:choice | mei:trill | mei:fermata | mei:breath | mei:artic | mei:mordent | mei:slur | mei:tie | mei:annot[not(tokenize(normalize-space(@type), ' ') = ('jp.text.note', 'jp.text.basis', 'jp.text.header'))]">
      <sch:assert id="P12-id" test="@xml:id"
        >P12: <sch:value-of select="local-name()"/> without xml:id (anchors, grace notes, marks and relations carry their id as xml:id)</sch:assert>
    </sch:rule>
  </sch:pattern>

  <!-- P13. Candidate sets. §4 attachment with candidate targets: <choice xml:id> holding one <unclear cert> per
       candidate, each with the normal mark element; child ids are <id>-1, <id>-2, ...; the relation has one cert. -->
  <sch:pattern id="P13">
    <sch:rule context="mei:choice">
      <sch:let name="cid" value="@xml:id"/>
      <sch:assert id="P13-unclear" test="not(*[not(self::mei:unclear)]) and (every $u in mei:unclear satisfies count($u/*) = 1)"
        >P13: choice <sch:value-of select="@xml:id"/> holds only unclear elements, each with exactly one mark element</sch:assert>
      <sch:assert id="P13-cert" test="count(mei:unclear[@cert]) = count(mei:unclear) and count(distinct-values(mei:unclear/@cert)) = 1"
        >P13: choice <sch:value-of select="@xml:id"/>: every candidate has the same @cert (found: <sch:value-of select="string-join(mei:unclear/string(@cert), ', ')"/>)</sch:assert>
      <sch:assert id="P13-ids" test="every $k in 1 to count(mei:unclear) satisfies string(mei:unclear[$k]/*[1]/@xml:id) = concat($cid, '-', $k)"
        >P13: choice <sch:value-of select="@xml:id"/>: candidate ids are <sch:value-of select="@xml:id"/>-1, <sch:value-of select="@xml:id"/>-2, ... in order (found: <sch:value-of select="string-join(mei:unclear/*/string(@xml:id), ', ')"/>)</sch:assert>
    </sch:rule>
  </sch:pattern>
</sch:schema>
