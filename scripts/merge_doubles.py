#!/usr/bin/env python3
"""Merge same-pitch notes that are really ONE pluck detected twice. Writes a NEW file; never edits the input.
usage: merge_doubles.py NOTES_JSON MONO_WAV OUT_JSON [--gap 0.12] [--instrument guitar|mandolin]
A pair (same pitch, next in time) is a double when either
  * the gap is under --gap (default 0.12 s: a string cannot be plucked twice that fast), or
  * the first note is a STUB: 0.12 s or shorter and ending right where the next one starts (gap <= its length + 0.03 s, and under 0.25 s).
    In the guitar clip this was fixed on, all 16 doubles had exactly this shape; genuine repeats were 0.5 s apart.
Mandolin tremolo makes genuine fast repeats that look the same, so for --instrument mandolin a pair is merged only if the second onset is NOT a
real new attack (loudness rise across it under 3 dB). Keeps the onset with the biggest loudness jump. Not ear-verified."""
import argparse, json, wave
import numpy as np

def load_wav(path):
    w=wave.open(path); sr=w.getframerate(); return np.frombuffer(w.readframes(w.getnframes()),dtype=np.int16).astype(float)/32768, sr

def merge(notes, x, sr, gap=0.12, instrument='guitar'):
    """notes: list of note dicts (any order). Returns (new_list, merged_info)."""
    def rms(t0,t1):
        i,j=int(max(t0,0)*sr),int(t1*sr); s=x[i:j]; return float(np.sqrt((s**2).mean())+1e-6) if len(s)>0 else 1e-6
    def jump(t): return 20*np.log10(rms(t,t+0.03)/rms(t-0.04,t-0.01))      # dB rise across an onset
    def is_double(a,b):
        dt=b['t']-a['t']
        shape = dt<gap or ((a.get('dur') or 0.25)<=0.12 and dt<=(a.get('dur') or 0.25)+0.03 and dt<0.25)
        if not shape: return False
        return jump(b['t'])<3.0 if instrument=='mandolin' else True
    notes=sorted(notes,key=lambda n:n['t']); out=[]; merged=[]; i=0
    while i<len(notes):
        grp=[notes[i]]
        while i+len(grp)<len(notes) and notes[i+len(grp)]['pitch']==grp[-1]['pitch'] and is_double(grp[-1],notes[i+len(grp)]): grp.append(notes[i+len(grp)])
        best=max(grp,key=lambda n:jump(n['t'])) if len(grp)>1 else grp[0]
        if len(grp)>1: merged.append((round(grp[0]['t'],3),len(grp),round(best['t'],3)))
        out.append(best); i+=len(grp)
    return out, merged

if __name__=='__main__':
    ap=argparse.ArgumentParser(); ap.add_argument('notes'); ap.add_argument('wav'); ap.add_argument('out'); ap.add_argument('--gap',type=float,default=0.12)
    ap.add_argument('--instrument',choices=['guitar','mandolin'],default='guitar'); a=ap.parse_args()
    x,sr=load_wav(a.wav); d=json.load(open(a.notes)); out,merged=merge(d['notes'],x,sr,a.gap,a.instrument); n0=len(d['notes']); d['notes']=out
    json.dump(d,open(a.out,'w'),indent=1); print(f'{n0} -> {len(out)} notes; merged groups (first onset, size, kept onset): {merged}')
