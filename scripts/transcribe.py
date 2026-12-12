#!/usr/bin/env python3
"""Audio -> notes.json for the corrector app.   usage: transcribe.py AUDIO OUTDIR [--lo 55] [--hi 91] [--tuning-cents auto|N]
Run with python, ideally under: systemd-run --user --scope -p MemoryMax=4G -p MemorySwapMax=0"""
import argparse, os, sys, json, subprocess
ap=argparse.ArgumentParser(); ap.add_argument('audio'); ap.add_argument('out'); ap.add_argument('--lo',type=int,default=55,help='lowest playable MIDI pitch (mandolin G3=55)')
ap.add_argument('--hi',type=int,default=91); ap.add_argument('--instrument',choices=['mandolin','guitar'],default='mandolin',help='sets string names/open pitches stored in notes.json'); ap.add_argument('--tuning-cents',default='auto'); a=ap.parse_args()
os.makedirs(a.out,exist_ok=True); wav=os.path.join(a.out,'mono.wav')
subprocess.run(['ffmpeg','-y','-loglevel','error','-i',a.audio,'-ac','1','-ar','22050',wav],check=True)
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import librosa, numpy as np, tuning
y,sr=librosa.load(wav,sr=22050)
cents=tuning.estimate_cents(y,sr) if a.tuning_cents=='auto' else float(a.tuning_cents)
os.environ.update(PT_LO=str(a.lo),PT_HI=str(a.hi),PT_TUN=str(cents/100))
import cons, tx
print(f'duration {len(y)/sr:.1f}s, tuning {cents:+.0f} cents, candidates MIDI {a.lo}-{a.hi}')
bp=cons.bp_notes_file(a.audio); rows=cons.analyze(y,bp); notes=cons.tiers(rows)
for i,n in enumerate(notes): n.update(id=i,checked=False,src='auto')
d=dict(tuning_cents=round(cents),dur=round(len(y)/sr,3),lo=min(45,a.lo-10),hi=max(95,a.hi),instrument=(dict(names=['G','D','A','E'],open=[55,62,69,76],maxfret=17,min_pitch=a.lo) if a.instrument=='mandolin' else dict(names=['E','A','D','G','B','e'],open=[40,45,50,55,59,64],maxfret=17,min_pitch=a.lo)),notes=notes)
json.dump(d,open(os.path.join(a.out,'notes.json'),'w'),indent=1); json.dump(d,open(os.path.join(a.out,'notes_auto.json'),'w'),indent=1)
print(len(notes),'notes:',sum(n['tier']=='A' for n in notes),'tier A,',sum(n['tier']=='B' for n in notes),'tier B ->',a.out)
