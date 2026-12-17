"""Build the versioned duration correction and test typed mark placements."""
from pathlib import Path
import sys, csv, tempfile, json, shutil
import xml.etree.ElementTree as ET
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'src'/x) for x in ('','mei','repro')]
from jianpu_eval.jner.mei import to_mei,from_mei,q,XML_ID
from jianpu_eval.jner.model import WScore
import schematron as sch, validate, check_durations, verovio_check
ET.register_namespace('',q('mei')[:-3].strip('{}'))
out=Path(sys.argv[1] if len(sys.argv)>1 else ROOT/'build/revision').resolve()
out.mkdir(exist_ok=True, parents=True)
if not __debug__: raise RuntimeError("Run with assertions enabled")
xy=('ulx','uly','lrx','lry')
keys=('facs','tstamp','tstamp2')
def encode(xml,root):
    ET.indent(root,space=' ')
    return xml[:xml.index('<mei ')]+ET.tostring(root,encoding='unicode')+'\n'
def index(root):
    ids=[(e.get(XML_ID),e) for e in root.iter() if e.get(XML_ID)]
    assert len(ids)==len(dict(ids))
    return dict(ids)
def read_fields(xml):
    root=ET.fromstring(xml)
    ix=index(root)
    fields={}
    for el in root.iter(q('annot')):
        if not (any(t.startswith('jp.mark.') for t in el.get('type','').split())
                and any(k in el.attrib for k in keys)): continue
        item={'target':el.attrib['plist'],'type':el.attrib['type'],
              'links':{k:el.get(k) for k in keys if k in el.attrib},'zones':{}}
        assert ix[item['target'][1:]].tag==q('note')
        for ref in el.get('facs','').split():
            if not ref.startswith('#') or ref[1:] not in ix: raise ValueError(ref)
            zone=ix[ref[1:]]
            assert zone.tag==q('zone')
            item['zones'][ref[1:]]=[int(zone.attrib[k]) for k in xy]
        fields[el.attrib[XML_ID]]=item
    return fields
def write_fields(w,case,fields):
    xml,_=to_mei(w,case)
    root=ET.fromstring(xml)
    ix=index(root)
    for name,item in fields.items():
        el=ix[name]
        assert el.tag==q('annot') and el.get('type')==item['type'] and el.get('plist')==item['target']
        el.attrib.update(item['links'])
        for zid,coords in item['zones'].items():
            if zid not in ix:
                surfaces=list(root.iter(q('surface')))
                assert len(surfaces)==1
                ix[zid]=ET.SubElement(surfaces[0],q('zone'),{XML_ID:zid,**dict(zip(xy,map(str,coords)))})
            else:
                assert ix[zid].tag==q('zone') and [int(ix[zid].get(k)) for k in xy]==coords
    return encode(xml,root) if fields else xml
def timed(xml,onset):
    root=ET.fromstring(xml)
    ix=index(root)
    assert ix['a1'].get('dur')=='1'
    ix['m1'].attrib.update(tstamp=str(onset),tstamp2='1m+1')
    ET.SubElement(next(root.iter(q('staffDef'))),q('meterSig'),count='4',unit='4')
    bar=ET.SubElement(next(root.iter(q('section'))),q('measure'),right='single')
    layer=ET.SubElement(ET.SubElement(bar,q('staff'),n='1'),q('layer'),n='1')
    ET.SubElement(layer,q('rest'),{XML_ID:'tail','dur':'1','type':'jp.up.0 jp.down.0 jp.acc.none jp.ul.0 jp.aug.0 jp.dash.3'})
    return encode(xml,root)
def build():
    stem='madi_p0134'
    base=ROOT/'encodings/dizi15'
    source=json.loads((base/(stem+'.w.json')).read_text())
    note=source['anchors'][0]
    assert (note['id'],note['dashes'],note['dur'])==('a1',3,'2')
    note['dur']='4'
    wf=out/(stem+'.w.json')
    wf.write_text(json.dumps(source,ensure_ascii=False,indent=1)+'\n')
    x,_=to_mei(WScore.load(wf),json.loads((base/(stem+'.case.json')).read_text()))
    old=(base/(stem+'.mei')).read_text()
    assert ET.canonicalize(x)==ET.canonicalize(old.replace('dur="2"','dur="1"'))
    (out/(stem+'.mei')).write_text(x)
    with tempfile.TemporaryDirectory() as tmp:
        tmp=Path(tmp)
        for group in ('dizi15','gt30'):
            shutil.copytree(ROOT/'encodings'/group,tmp/'encodings'/group)
        shutil.copyfile(out/(stem+'.mei'),tmp/'encodings/dizi15'/(stem+'.mei'))
        total=check_durations.compare(tmp)
        assert total['disagreements']==0 and total['records']==607
    assert sum(1 for d in ('dizi15','gt30') for f in (ROOT/'encodings'/d).glob('*.mei')
               if not read_fields(f.read_text()))==45
    src=ROOT/'positions/recorded'
    paths={}
    for a,b in [('hook','M83_facs-last'),('hook_shift','M83_facs-wrong'),('waves','M134_region'),('waves_shift','M134_facs-wrong')]:
        paths[a]=src/(b+'.mei')
    base_xml=paths['waves'].read_text()
    for k,n in [('timed',3),('timed_shift',2)]:
        paths[k]=out/(k+'.mei')
        paths[k].write_text(timed(base_xml,n))
    assert paths['timed'].read_text().replace('tstamp="3"', 'tstamp="2"')==paths['timed_shift'].read_text()
    try: read_fields(base_xml.replace('#e2 #e3','#bad #e3'))
    except ValueError: pass
    else: raise AssertionError('unresolved zone')
    checks=[out/(stem+'.mei')]
    rows=[]
    pairs={}
    for name,f in paths.items():
        x=f.read_text()
        w,c,_=from_mei(x)
        before=read_fields(x)
        assert len(before)==1
        plain=to_mei(w,c)[0]
        assert not read_fields(plain)
        enhanced=write_fields(w,c,json.loads(json.dumps(before)))
        assert read_fields(enhanced)==before
        with tempfile.TemporaryDirectory() as tmp:
            run=verovio_check.run_one(f,'C1_default',Path(tmp))
            assert run['loaded'] and run['returncode']==0
            export=(Path(tmp)/'export.mei').read_text()
            el=index(ET.fromstring(export))['m1']
            links=before['m1']['links']
            assert all(el.get(k)==v for k,v in links.items())
        key=name.split('_')[0]
        if name==key: pairs[key]=(plain,enhanced)
        else:
            p,e=pairs[key]
            assert p==plain and read_fields(e)!=read_fields(enhanced)
        result=out/(name+'_roundtrip.mei')
        result.write_text(enhanced)
        checks.extend([f,result])
        rows.append([name,links['facs'],links.get('tstamp',''),links.get('tstamp2',''),True,False,True])
    full=sch.validate_many(checks)
    local=sch.validate_many(checks,xsl=sch.build_profile())
    with (out/'checks.csv').open('w') as stream:
        table=csv.writer(stream,lineterminator='\n')
        table.writerow(['file','rng','embedded','subset','profile'])
        for f in checks:
            a,b=full[str(f)],local[str(f)]
            assert a['fired_rules'] and b['fired_rules']
            issues=[len(validate.check_rng(f)),len(a['errors'])+len(a['warnings']),len(validate.check_sch(f)),len(b['errors'])+len(b['warnings'])]
            print(f.name,issues)
            assert issues[0]==issues[1]==0
            if 'timed' not in f.name: assert not any(issues)
            table.writerow([f.name,*issues])
    with (out/'fields.csv').open('w') as stream:
        table=csv.writer(stream,lineterminator='\n')
        table.writerow(['variant','facs','tstamp','tstamp2','Verovio_links','original_reader_links','adapter_links_and_rectangles'])
        table.writerows(rows)
if __name__=='__main__': build()
