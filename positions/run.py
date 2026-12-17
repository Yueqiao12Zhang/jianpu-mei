"""Probe sign locations without changing archived scores. Run with the release dependencies installed."""
from pathlib import Path
import csv,json,sys,tempfile,hashlib
import xml.etree.ElementTree as ET
root=Path(sys.argv[1]).resolve()
out=Path(sys.argv[2] if len(sys.argv)>2 else 'build').resolve()
out.mkdir(parents=True,exist_ok=True)
sys.path[:0]=[str(root/'src'),str(root/'src/mei'),str(root/'src/repro')]
import schematron as sch, validate, verovio_check as v
from jianpu_eval.jner.mei import q, XML_ID, from_mei, to_mei
ET.register_namespace('',q('mei')[:-3].strip('{}'))
# Approximate page pixel bounds. h is the hook or wedge. e1 to e3 are extension slots.
boxes={
 83:dict(e1=(712,765,750,781),e2=(825,769,863,784),e3=(916,765,953,780),h=(958,742,985,766)),
 134:dict(e1=(638,2256,671,2271),e2=(722,2253,758,2275),e3=(810,2253,847,2275)),
 145:dict(h=(305,2068,618,2105)),
 178:dict(h=(929,1688,1048,1717))}
def index(tree):
    ids=[(el.get(XML_ID),el) for el in tree.iter() if el.get(XML_ID)]
    assert len(ids)==len(dict(ids))
    return dict(ids)
def make(page,case):
    src=(root/f'encodings/dizi15/madi_p{page:04}.mei').read_text()
    if case=='archive': return src
    r=ET.fromstring(src)
    ix=index(r)
    note='a29' if page==178 else 'a1'
    assert ix[note].get('dur')==('2' if page==134 else '1')
    if page==134: ix[note].set('dur','1')
    bar=next(m for m in r.iter(q('measure')) if ix[note] in m.iter())
    surface=next(r.iter(q('surface')))
    for name,box in boxes[page].items():
        ET.SubElement(surface,q('zone'),{XML_ID:name,**dict(zip(('ulx','uly','lrx','lry'),map(str,box)))})
    if page==145:
        marker=ET.SubElement(bar,q('annot'),{XML_ID:'hp','type':'jp.mark.decresc jp.target.single','plist':'#a1'})
    else:
        marker=ix['m5' if page==178 else 'm1']
    marker.set('facs','#e2 #e3' if page==134 else '#h')
    if page in (83,134):
        target=('#e3' if page==83 else '#e2 #e3')
        if case in ('shift','facs-wrong'):target='#e2' if page==83 else '#e1 #e2'
        if case in ('facs-last','facs-wrong'):
            marker.set('facs',('#h ' if page==83 else '')+target)
        if case=='positions':
            for i in (1,2,3):
                ET.SubElement(bar,q('annot'),{XML_ID:f'p{i}','type':'extension '+('wave' if page==134 and i>1 else 'dash'),
                                   'n':str(i),'plist':'#'+note,'facs':f'#e{i}'})
            marker.set('plist',target.replace('#e','#p'))
        elif case in ('link','shift'):
            marker.set('corresp',target)
    if page==178 and case.startswith('beat'):
        # Two artificial readings of the same region. Append a rest bar solely to anchor the end.
        marker.tag=q('hairpin')
        marker.attrib.clear()
        marker.attrib.update({XML_ID:'m5','form':'dim','staff':'1','facs':'#h',
                              'tstamp':case[4:],'tstamp2':'1m+1'})
        sec=next(r.iter(q('section')))
        b=ET.SubElement(sec,q('measure'),right='single')
        ET.SubElement(ET.SubElement(ET.SubElement(b,q('staff'),n='1'),q('layer'),n='1'),q('rest'),{XML_ID:'tail', 'dur':'1', 'type':'jp.up.0 jp.down.0 jp.acc.none jp.ul.0 jp.aug.0 jp.dash.3'})
    title=next(r.iter(q('title')))
    title.text+=" / experimental copy"
    ET.indent(r,space=' ')
    return src[:src.index('<mei ')]+ET.tostring(r,encoding='unicode')+'\n'
cases={83:['archive','region','facs-last','facs-wrong','link','shift','positions'],134:['archive','region','facs-wrong','link','shift','positions'],
       145:['archive','region'],178:['archive','region','beat3.5','beat4']}
files={}
for page,labels in cases.items():
    for label in labels:
        f=out/f'M{page}_{label}.mei'
        f.write_text(make(page,label),encoding='utf8')
        files[f]=(page,label)
def inspect(source,dest,ids):
    source=index(ET.fromstring(source))
    dest=index(ET.fromstring(dest))
    lost=[]
    for i in ids:
        if i not in source:continue
        if i not in dest or source[i].tag!=dest[i].tag:
            lost.append(i);continue
        for k,val in source[i].attrib.items():
            if k!=XML_ID and dest[i].get(k)!=val:lost.append(i+'/@'+k)
    return ','.join(lost)
full=sch.validate_many(files)
prof=sch.validate_many(files,xsl=sch.build_profile())
rows=[]
roundtrips={}
exports={}
for f,(page,label) in files.items():
    s=full[str(f)];p=prof[str(f)]
    assert s['fired_rules']>0 and p['fired_rules']>0
    rng=validate.check_rng(f)
    partial=validate.check_sch(f)
    mark={83:'m1',134:'m1',145:'hp',178:'m5'}[page]
    ids=[mark,*boxes[page],'p1','p2','p3']
    xml=f.read_text()
    byid=index(ET.fromstring(xml))
    w,case,warn=from_mei(xml)
    try:
        rexml,_=to_mei(w,case)
        reader=inspect(xml,rexml,ids)
        roundtrips[(page,label)]=rexml
    except KeyError as exc:
        if label!='positions': raise
        reader='KeyError '+str(exc)
    with tempfile.TemporaryDirectory() as tmp:
        d=Path(tmp)
        run=v.run_one(f,'C1_default',d)
        assert run['loaded'] and run['returncode']==0
        export=(d/'export.mei').read_text()
        exports[page,label]=index(ET.fromstring(export))[mark].attrib if mark in byid else {}
        svgs=json.loads((d/'all.svg.json').read_text())
        shapes=[n.tag.split('}')[-1] for svg in svgs for g in ET.fromstring(svg).iter()
                if g.get('id')==mark for n in g.iter() if n!=g and n.tag.split('}')[-1] not in ('desc','title','g')]
        points=[n.get('points','') for svg in svgs for g in ET.fromstring(svg).iter()
                if g.get('id')==mark for n in g.iter() if n.tag.split('}')[-1]=='polyline']
        log=run['log']
    marker=byid.get(mark)
    resolved=marker.get('corresp',marker.get('facs','')) if marker is not None else ''
    row=dict(file=f.name,rng=len(rng),mei_errors=len(s['errors']),mei_warnings=len(s['warnings']),
             subset=len(partial),profile_errors=len(p['errors']),profile_warnings=len(p['warnings']),
             rules=','.join(sorted(set(p['failed_ids']))),linked_regions=resolved,
             verovio=run['version'],log_count=len(log),export_changes=inspect(xml,export,ids),
             svg_shapes=','.join(shapes),polyline=' '.join(points),reader_writer_changes=reader)
    rows.append(row)
    print(f.name,'validation',row['rng'],row['mei_errors'],row['mei_warnings'],row['subset'],row['rules'],
          'verovio',len(log),row['export_changes'],row['svg_shapes'],'profile cycle',reader,flush=True)
    if rng or s['errors'] or s['warnings'] or log or partial:print((rng+s['errors']+s['warnings']+log+partial)[:2])
comparisons=[]
for page,a,b in [(83,'facs-last','facs-wrong'),(134,'region','facs-wrong'),(178,'beat3.5','beat4')]:
    left,right=[out/f'M{page}_{lab}.mei' for lab in (a,b)]
    assert left.read_text()!=right.read_text()
    key='tstamp' if page==178 else 'facs'
    mark='m5' if page==178 else 'm1'
    x,y=ET.parse(left).getroot(),ET.parse(right).getroot()
    u,vv=index(x)[mark],index(y)[mark]
    old,new=u.get(key),vv.get(key)
    assert old!=new
    u.set(key,new)
    assert ET.tostring(x)==ET.tostring(y)
    assert exports[page,a][key]==old and exports[page,b][key]==new
    assert roundtrips[page,a]==roundtrips[page,b]
    comparisons.append(dict(page=page,first=a,second=b,attribute=key,first_value=old,second_value=new,
        verovio_preserved=True,same_after_profile_cycle=True,
        output_sha256=hashlib.sha256(roundtrips[page,a].encode()).hexdigest()))
assert len(rows)==19
assert all(not (row['rng'] or row['mei_errors'] or row['mei_warnings'] or row['log_count'] or row['export_changes']) for row in rows)
assert sum(not (row['subset'] or row['profile_errors'] or row['profile_warnings']) for row in rows)==11
with (out/'pairs.csv').open('w',newline='') as h:
    writer=csv.DictWriter(h,fieldnames=comparisons[0],lineterminator='\n')
    writer.writeheader()
    writer.writerows(comparisons)
with (out/'results.csv').open('w',newline='') as h:
    writer=csv.DictWriter(h,fieldnames=rows[0],lineterminator='\n')
    writer.writeheader()
    writer.writerows(rows)
