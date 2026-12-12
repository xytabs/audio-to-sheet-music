#!/usr/bin/env python3
"""Measure repeat_check on synthetic melodies with known truth: repeated figures + filler, random corruption, and (the risky case)
genuine variations that the check would wrongly 'fix'.   usage: calibrate_repeats.py [--seeds 200] [--variation 0.0]"""
import argparse, random, os, sys
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__))); import repeat_check as rc
ap=argparse.ArgumentParser(); ap.add_argument('--seeds',type=int,default=200); ap.add_argument('--variation',type=float,default=0.0); ap.add_argument('--corrupt',type=float,default=0.12); ap.add_argument('--len',type=int,default=4); a=ap.parse_args()
SCALE=[64,66,68,69,71,73,75,76,78,80]
def build(rng):
    fig=[rng.choice(SCALE[3:8]) for _ in range(rng.choice([4,5,6]))]; truth=[];T=[];t=0.0;genuine=[]
    for rep in range(rng.randint(4,9)):
        f=list(fig)
        for k in range(len(f)):
            if rng.random()<a.variation: f[k]=rng.choice(SCALE); genuine.append(len(truth)+k)
        for k,p in enumerate(f): truth.append(p); T.append(t); t+=0.18+rng.uniform(-0.02,0.02)
        for _ in range(rng.randint(1,3)): truth.append(rng.choice(SCALE)); T.append(t); t+=rng.uniform(0.2,0.5)     # filler between repeats
        t+=rng.uniform(0,0.3)
    return truth,T,set(genuine)
from collections import Counter
conf_ok=Counter(); conf_all=Counter()
tot=dict(corrupt=0,fixed=0,wrong_fix=0,fp_on_good=0,good=0,fp_on_genuine=0)
for seed in range(a.seeds):
    rng=random.Random(seed); truth,T,genuine=build(rng); notes=[]; bad=set()
    for i,(p,t) in enumerate(zip(truth,T)):
        q=p; tier='A'
        if rng.random()<a.corrupt: q=p+rng.choice([12,-12,1,-1,2,-2,5]); bad.add(i); tier='B' if rng.random()<0.8 else 'A'
        elif rng.random()<0.3: tier='B'
        notes.append(dict(t=t,pitch=q,tier=tier))
    pr={p['i']:p for p in rc.proposals(notes,a.len)}
    for i,p in pr.items():
        k=p['confidence'].split(' ')[0].rstrip(':'); conf_all[k]+=1; conf_ok[k]+=(i in bad and p['suggest']==truth[i])
    for i in range(len(truth)):
        if i in bad:
            tot['corrupt']+=1
            if i in pr: tot['fixed' if pr[i]['suggest']==truth[i] else 'wrong_fix']+=1
        else:
            tot['good']+=1
            if i in pr: tot['fp_on_genuine' if i in genuine else 'fp_on_good']+=1
c=tot['corrupt']; print(f"seeds {a.seeds}, corruption {a.corrupt}, genuine variation {a.variation}")
print(f"corrupted notes {c}: suggestion made & correct {tot['fixed']} ({100*tot['fixed']/c:.0f}%), made & wrong {tot['wrong_fix']}, no suggestion {c-tot['fixed']-tot['wrong_fix']}")
print(f"untouched notes {tot['good']}: wrongly questioned {tot['fp_on_good']+tot['fp_on_genuine']} ({100*(tot['fp_on_good']+tot['fp_on_genuine'])/tot['good']:.1f}%), of which real variations {tot['fp_on_genuine']}")
print('by confidence label (suggestion right / made):',{k:f'{conf_ok[k]}/{conf_all[k]} = {100*conf_ok[k]/conf_all[k]:.0f}%' for k in conf_all})
