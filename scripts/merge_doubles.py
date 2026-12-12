#!/usr/bin/env python3
"""Merge same-pitch notes closer than --gap (default 0.12 s): a string cannot be plucked twice that fast, so these are one pluck (or a pre-attack
trigger). Keeps the onset with the biggest loudness jump in MONO_WAV (the real attack), drops the others. Writes a NEW file; never edits the input.
usage: merge_doubles.py NOTES_JSON MONO_WAV OUT_JSON [--gap 0.12]"""
import argparse, json, wave
import numpy as np
ap=argparse.ArgumentParser(); ap.add_argument('notes'); ap.add_argument('wav'); ap.add_argument('out'); ap.add_argument('--gap',type=float,default=0.12); a=ap.parse_args()
w=wave.open(a.wav); sr=w.getframerate(); x=np.frombuffer(w.readframes(w.getnframes()),dtype=np.int16).astype(float)/32768
def rms(t0,t1):
    i,j=int(max(t0,0)*sr),int(t1*sr); s=x[i:j]; return float(np.sqrt((s**2).mean())+1e-6) if len(s)>0 else 1e-6
def jump(t): return 20*np.log10(rms(t,t+0.03)/rms(t-0.04,t-0.01))      # dB rise across the onset
d=json.load(open(a.notes)); notes=sorted(d['notes'],key=lambda n:n['t']); out=[]; i=0; merged=[]
while i<len(notes):
    grp=[notes[i]]
    while i+len(grp)<len(notes) and notes[i+len(grp)]['pitch']==grp[-1]['pitch'] and notes[i+len(grp)]['t']-grp[-1]['t']<a.gap: grp.append(notes[i+len(grp)])
    best=max(grp,key=lambda n:jump(n['t'])) if len(grp)>1 else grp[0]
    if len(grp)>1: merged.append((round(grp[0]['t'],3),len(grp),round(best['t'],3)))
    out.append(best); i+=len(grp)
d['notes']=out; json.dump(d,open(a.out,'w'),indent=1)
print(f'{len(notes)} -> {len(out)} notes; merged groups (first onset, size, kept onset): {merged}')
