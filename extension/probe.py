"""Rebuild the held-note examples and inspect MEI 5.1 and Verovio round trips."""
from pathlib import Path
import json
import sys
import xml.etree.ElementTree as ET
import tempfile


ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / 'src/mei'), str(ROOT / 'src/repro')]
import validate
import schematron
import verovio_check as V

NS = 'http://www.music-encoding.org/ns/mei'
ID = '{http://www.w3.org/XML/1998/namespace}id'
ET.register_namespace('', NS)
def add(parent, tag, identifier=None, **attrs):
    if identifier:
        attrs = {ID: identifier, **attrs}
    return ET.SubElement(parent, '{'+NS+'}'+tag, attrs)

# Approximate boxes in the source page image (1856 by 3030).
boxes = [(638,2256,671,2271),(722,2253,758,2275),(810,2253,847,2275)]
def construct(which):
    root = ET.Element('{'+NS+'}mei', meiversion='5.1')
    fd = add(add(root,'meiHead'),'fileDesc')
    add(add(fd,'titleStmt'),'title').text = 'Breath vibrato, constructed example: ' + which
    add(fd,'pubStmt')
    music = add(root,'music')
    timed = which in ('time','combined','zones','positions','early','mislinked','dangling')
    spatial = which not in ('note','time')
    positions = which in ('positions','early','mislinked','dangling')
    if spatial:
        surface = add(add(music,'facsimile'),'surface','page',ulx='0',uly='0',lrx='1856',lry='3030')
        for i,box in enumerate(boxes,1):
            z = add(surface,'zone','z'+str(i),**dict(zip(('ulx','uly','lrx','lry'),map(str,box))))
            if which=='zones':
                z.set('type','extension '+('dash' if i==1 else 'wave'))
                z.set('n',str(i))
    score = add(add(add(music,'body'),'mdiv'),'score')
    staffdef=add(add(add(score,'scoreDef'),'staffGrp'),'staffDef',n='1',lines='5')
    add(staffdef,'meterSig',count='4',unit='4')
    section = add(score,'section')
    bar = add(section,'measure',n='1')
    layer = add(add(bar,'staff',n='1'),'layer',n='1')
    note = add(layer,'note','n1',deg='5',dur='1',type='jp.up.0 jp.down.1 jp.acc.none jp.ul.0 jp.aug.0 jp.dash.3')
    if which=='zones':
        note.set('facs','#z1 #z2 #z3')
    if positions:
        for i in (1,2,3):
            add(bar,'annot','p'+str(i),type='extension '+('dash' if i==1 else 'wave'),
                n=str(i),plist='#n1',staff='1',tstamp=str(i+1),facs='#z'+str(i))
    attrs = dict(type='breath-vibrato',plist='#n1',staff='1')
    if timed:
        attrs.update(tstamp='2' if which=='early' else '3',tstamp2='1m+1')
    if spatial:
        attrs.update(facs='#z2 #z3')
    if positions:
        attrs.update(plist={'mislinked':'#p1 #p2','dangling':'#p2 #bad'}.get(which,'#p2 #p3'))
    add(bar,'annot','v1',**attrs)
    bar2=add(section,'measure',n='2')
    add(add(add(bar2,'staff',n='1'),'layer',n='1'),'mRest')
    ET.indent(root, '  ')
    return ET.tostring(root, encoding='unicode')+'\n'

def fields(text):
    root=ET.fromstring(text)
    els={e.get(ID):e for e in root.iter() if e.get(ID)}
    keys=('n','type','facs','plist','staff','tstamp','tstamp2','ulx','uly','lrx','lry','dur','deg','count','unit')
    for e in root.iter('{'+NS+'}meterSig'):
        els['meter'] = e
        break
    return {k:{a:els[k].get(a) for a in keys if els[k].get(a) is not None}
            for k in ('meter','n1','v1','z1','z2','z3','p1','p2','p3') if k in els}

def evaluate(f, spatial_only=False):
    # Independent expectations for this particular four-beat source, not general MEI constraints.
    t=f.get('v1',{})
    errors=[]
    if (t.get('tstamp'),t.get('tstamp2'))!=('3','1m+1'):
        errors.append('interval')
    if t.get('facs','').split()!=['#z2','#z3']:
        errors.append('technique regions')
    if spatial_only:
        if t.get('plist')!='#n1' or f.get('n1',{}).get('facs','').split()!=['#z1','#z2','#z3']:
            errors.append('note link')
    elif t.get('plist','').split()!=['#p2','#p3']:
        errors.append('technique targets')
    for i,box in enumerate(boxes,1):
        slot=f.get('p'+str(i),{})
        if spatial_only:
            z=f.get('z'+str(i),{})
            if (z.get('n'),z.get('type'))!=(str(i),'extension '+('dash' if i==1 else 'wave')):
                errors.append('zone label '+str(i))
        elif (slot.get('n'),slot.get('plist'),slot.get('type'),slot.get('tstamp'),slot.get('facs'))!=(
            str(i),'#n1','extension '+('dash' if i==1 else 'wave'),str(i+1),'#z'+str(i)):
            errors.append('position '+str(i))
        zone=f.get('z'+str(i),{})
        if [zone.get(x) for x in ('ulx','uly','lrx','lry')]!=list(map(str,box)):
            errors.append('zone '+str(i))
    if f.get('n1',{}).get('dur')!='1':
        errors.append('duration')
    return errors

def main():
    out=Path(sys.argv[1] if len(sys.argv)>1 else 'build/extension')
    out.mkdir(exist_ok=True,parents=True)
    paths=[]
    for label in ['note','time','regions','combined','zones','positions','early','mislinked','dangling']:
        path=out/(label+'.mei')
        path.write_text(construct(label),encoding='utf8')
        paths.append(path)
    full=schematron.validate_many(paths)
    report={}
    for path in paths:
        label=path.stem
        rule=full[str(path)]
        src=fields(path.read_text(encoding='utf8'))
        r=report[label]={'rng':validate.check_rng(path),'schematron':rule,'input':src,
                         'fixture_checks_failed':evaluate(src,label=='zones')}
        if label in ('note','time','regions','combined'):
            r.pop('fixture_checks_failed')
        if label in ('early','mislinked','dangling') or r['rng'] or rule['errors'] or rule['warnings']:
            continue
        with tempfile.TemporaryDirectory() as directory:
            d=Path(directory)
            run=V.run_one(path,'C1_default',d)
            r['verovio']=run
            if (d/'export.mei').exists():
                xml=(d/'export.mei').read_text(encoding='utf8')
                exp=fields(xml)
                r.update(export=exp,version=ET.fromstring(xml).get('meiversion'),
                         changed=[f'{k}/@{a}' for k in src for a,v in src[k].items() if exp.get(k,{}).get(a)!=v],
                         export_checks_failed=evaluate(exp,label=='zones'))
                if label in ('note','time','regions','combined'):
                    r.pop('export_checks_failed')
                svgs=json.loads((d/'all.svg.json').read_text())
                r['svg_descendants']={e.get('id'):[n.tag.split('}')[-1] for n in e.iter() if n is not e]
                            for svg in svgs for e in ET.fromstring(svg).iter() if e.get('id') in ('v1','p1','p2','p3')}
    (out/'results.json').write_text(json.dumps(report,indent=2,ensure_ascii=False)+'\n')
    for label,r in report.items():
        print(label,r['rng'][:1],r['schematron']['errors'][:1],r['schematron']['warnings'][:1],r.get('changed'),r.get('svg_descendants'))
    verify(report)

def verify(report):
    """Check the recorded observations with the pinned toolchain."""
    for label, r in report.items():
        check = r['schematron']
        assert not r['rng'] and not check['errors'] and check['fired_rules'] > 0, label
        assert len(check['warnings']) == int(label == 'dangling'), label
        if label in ('early', 'mislinked', 'dangling'):
            expected = 'interval' if label == 'early' else 'technique targets'
            assert r['fixture_checks_failed'] == [expected], label
            continue
        v = r['verovio']
        assert v['loaded'] and v['pages'] == 1 and not v['log'] and v['returncode'] == 0, label
        assert r['changed'] == (['z1/@n', 'z2/@n', 'z3/@n'] if label == 'zones' else []), label
        expected = ['v1', 'p1', 'p2', 'p3'] if label == 'positions' else ['v1']
        assert r['svg_descendants'] == {k: ['desc'] for k in expected}, label
        if label in ('positions', 'zones'):
            assert not r['fixture_checks_failed'], label
            assert r['export_checks_failed'] == ([] if label == 'positions' else
                                                  ['zone label 1','zone label 2','zone label 3']), label
    print('Verified six encodings and three controls.')

if __name__ == '__main__':
    main()
