"""Aggregate the locked audit. Inputs from n1.py, no changes to scoring."""
from collections import Counter
from pathlib import Path
import csv, sys, json
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/'src'))
from jianpu_eval.jner.model import WScore
from jianpu_eval.jner.scoring import score_sample
from jianpu_eval.jner.baselines import omr_ned
manifest=json.loads((root/'encodings/n1/manifest.json').read_text())
dat=Path(sys.argv[1] if len(sys.argv)>1 else root/'results/n1/summary.json')
raw=json.loads(dat.read_text())
samples=raw.get('summary',raw)['samples']
systems={}
for sample,info in zip(samples,manifest['sample'],strict=True):
    assert sample['id']==info['id']
    ref,pred=(WScore.load(root/info[k]) for k in ('reference','output'))
    score=score_sample(ref,pred,'core')
    assert all(score[k]==v for k,v in info['frozen_core_counts'].items())
    other=omr_ned(ref,pred)
    a=sample['alignment']['pairs']
    e=sample['tokens_end_to_end']['all']
    row=systems.setdefault(sample['system'],Counter())
    row.update(lines=1,ref_events=len(ref.anchors),out_events=len(pred.anchors),
               ref_signs=score['N_G'],out_signs=score['N_P'],pairs=a['TP'],manual_pairs=a['TP']+a['FN'],
               auto_pairs=a['TP']+a['FP'],labels=e['TP']+e['FN'],reports=e['TP']+e['FP'],
               overlap=e['TP'],extra=e['FP'],missed=e['FN'],unmatched=score['FP']+score['FN'],
               EER_edits=score['eer']['edits'],EER_ref=score['eer']['n_ref'],
               NED_cost=other['cost'],NED_symbols=other['n_ref']+other['n_pred'])
tot=sum(systems.values(),Counter())
assert (tot['overlap'],tot['extra'],tot['missed'],tot['pairs'])==(60,57,2,81)
systems['Total']=tot
out=csv.writer(sys.stdout,lineterminator='\n')
out.writerow(['system',*tot.keys()])
for name,row in systems.items():
    out.writerow([name,*(row[k] for k in tot)])
