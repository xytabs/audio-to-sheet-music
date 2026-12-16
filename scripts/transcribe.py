#!/usr/bin/env python3
"""Audio -> notes.json for the corrector app.   usage: transcribe.py AUDIO OUTDIR [--lo 55] [--hi 91] [--floor N] [--instrument guitar|mandolin] [--tuning-cents auto|N]
Run with python, ideally under: systemd-run --user --scope -p MemoryMax=4G -p MemorySwapMax=0"""
import argparse, os, sys, json, subprocess
ap=argparse.ArgumentParser(); ap.add_argument('audio'); ap.add_argument('out'); ap.add_argument('--lo',type=int,default=55,help='lowest playable MIDI pitch (mandolin G3=55)')
ap.add_argument('--hi',type=int,default=91); ap.add_argument('--floor',type=int,default=None,help='stem floor: notes below it with no attack are dropped (default 51 = D#3 for guitar, 0 for mandolin; use 0 for a full-range recording)'); ap.add_argument('--instrument',choices=['mandolin','guitar'],default='mandolin',help='sets string names/open pitches stored in notes.json'); ap.add_argument('--tuning-cents',default='auto'); ap.add_argument('--autofix',action='store_true',help='also run the self-correction pass (autofix.py), which changes some pitches; off by default'); a=ap.parse_args()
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
import merge_doubles, wave
x_,sr_=merge_doubles.load_wav(wav); n0=len(notes); notes,mg=merge_doubles.merge(notes,x_,sr_,instrument=a.instrument)
if mg: print(f'merged {n0-len(notes)} double detections (one pluck found twice): first onsets {[m[0] for m in mg]}')
import guards
floor=a.floor if a.floor is not None else (51 if a.instrument=='guitar' else 0)
G=guards.evaluate(notes,x_,sr_,floor,cents=cents,lo=a.lo,hi=a.hi)
if G:
    notes,gone=guards.apply(notes,G)
    for f in G: print(f"  guard {f['action']:4s} {f['t']:7.3f}s {f['name']:4s} {f['why']}")
    json.dump([dict(f) for f in G],open(os.path.join(a.out,'guard_report.json'),'w'),indent=1)
    print(f"guards: dropped {len(gone)} note(s) the audio rejects (first note too quiet / below floor {floor} with no attack); see guard_report.json. A dropped note may be a missing real note: listen there.")
if a.autofix:
    import copy, autofix
    raw=copy.deepcopy(notes)
    notes,FX=autofix.fix(notes,x_,sr_,cents=cents,lo=a.lo,hi=a.hi)
    for f in FX: print(f"  autofix {f['rule']} {f['t']:7.3f}s {f['old']:4s} -> {f['new']:4s}  {f['why']}")
    print(f"autofix: changed {len(FX)} note(s) where the evidence is strong (old pitch kept in the note's alternatives; raw output in notes_uncorrected.json). Weak, out-of-key and no-attack cases are left as flags: listen to them.")
import near_duplicates
P_=near_duplicates.mark_notes(notes,x_,sr_,instrument=a.instrument)
if P_: print(f"near-duplicates: {len(P_)} octave pair(s) marked (no notes deleted); the corrector page outlines them. Which one is extra is instrument-dependent: see near_duplicates.py")
for i,n in enumerate(notes): n.update(id=i,checked=False,src='auto')
d=dict(tuning_cents=round(cents),dur=round(len(y)/sr,3),lo=min(45,a.lo-10),hi=max(95,a.hi),instrument=(dict(names=['G','D','A','E'],open=[55,62,69,76],maxfret=17,min_pitch=a.lo) if a.instrument=='mandolin' else dict(names=['E','A','D','G','B','e'],open=[40,45,50,55,59,64],maxfret=17,min_pitch=a.lo)),notes=notes)
json.dump(d,open(os.path.join(a.out,'notes.json'),'w'),indent=1); json.dump(d,open(os.path.join(a.out,'notes_auto.json'),'w'),indent=1)
if a.autofix:
    for i,n in enumerate(raw): n.update(id=i,checked=False,src='auto')
    json.dump(dict(d,notes=raw),open(os.path.join(a.out,'notes_uncorrected.json'),'w'),indent=1)
print(len(notes),'notes:',sum(n['tier']=='A' for n in notes),'tier A,',sum(n['tier']=='B' for n in notes),'tier B ->',a.out)
