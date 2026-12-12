#!/usr/bin/env python3
"""List notes at/above a pitch and score each against its alternatives, to catch overtones mistaken for notes.
usage: review_high.py AUDIO_MONO_WAV NOTES_JSON [--min 80] [--tuning-cents 12] [--lo 55]
Look for: a high note whose energy is really the 2nd-5th harmonic of a lower in-key candidate that has a strong fundamental;
out-of-key picks (A#, F, G, C in E major); peaks in a 2:3:4 ratio (= a lower note with weak fundamental). Then also check the melodic context."""
import argparse, os, sys, json
ap=argparse.ArgumentParser(); ap.add_argument('wav'); ap.add_argument('notes'); ap.add_argument('--min',type=int,default=80)
ap.add_argument('--tuning-cents',type=float,default=0); ap.add_argument('--lo',type=int,default=55); a=ap.parse_args()
os.environ.update(PT_LO=str(a.lo),PT_TUN=str(a.tuning_cents/100)); sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import numpy as np, librosa, tx, hs
from scipy.signal import find_peaks
N=['C','C#','D','D#','E','F','F#','G','G#','A','A#','B']; nm=lambda m:f'{N[m%12]}{m//12-1}'
y,sr=librosa.load(a.wav,sr=tx.SR); S=tx.stft_mag(y); notes=json.load(open(a.notes))['notes']
for i,n in enumerate(notes):
    if n['pitch']<a.min: continue
    r=tx.attack(S,n['t']); Ssc,fund=hs.scores(hs.compress(r)); sel=(tx.FREQS>150)&(tx.FREQS<3500)
    pk,_=find_peaks(np.where(sel,r,0),height=r[sel].max()*0.1,distance=3); pk=np.sort(pk[np.argsort(-r[pk])][:7])
    print(f"#{i+1} {n['t']}s {nm(n['pitch'])}  peaks: "+' '.join(f'{tx.FREQS[p]:.0f}({20*np.log10(r[p]/r[sel].max()):+.0f})' for p in pk))
    print('     best-supported: '+', '.join(f'{nm(int(hs.MIDI[j]))} S={Ssc[j]:.2f} f={fund[j]:.2f}' for j in np.argsort(-Ssc)[:5]))
