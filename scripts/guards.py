#!/usr/bin/env python3
"""Evidence guards for notes that a separated stem makes unreliable. numpy only.  Reports; `apply()` drops only what the audio clearly rejects.
Written after a test song A lead-guitar stem: the user found the FIRST note wrong and EVERY note at D3 or lower wrong.
What the audio showed:
  * first note: the clip was near-silent (-65..-78 dB) until a faint smear at -52 dB, ~33 dB under the first real pluck. Not a pluck.
  * low notes: 8 of 9 had NO attack (loudness rise over the previous 100 ms of 0 to -8 dB); the energy was an octave up or on other notes.
    Separator stems keep little below ~E3 (A2 = 110 Hz, D3 = 147 Hz); low 'notes' there are ring/tails/bleed, and the harmonic-support scorer
    prefers the lowest pitch whose partials are all present, which is exactly the octave BELOW the real note.
Validation (test song B lead stem, 539 automatic notes vs the user's hand corrections):  all 16 notes R2 would drop were changed (11, almost all D3 -> A4)
or deleted (5) by the user; none was kept at the same pitch, while 78% of ALL automatic notes were kept as they were. So these notes are wrong.
BUT 11 of the 16 were real plucks of a DIFFERENT pitch, and the 'strongest' pitch reported below matched the user's note only 1 time in 12:
do NOT use `strongest` as a replacement; it is only a hint of where to look. A dropped note may be a missing note: listen there.
Rules (thresholds are from those two clips; not ear-verified):
  R1 quiet first note: first note's level (RMS over its first 100 ms) is >= 20 dB below the median note level          -> drop
  R2 below the floor (pitch < floor, default 51 = D#3 for guitar stems), no real attack (rise < 3 dB)               -> drop
  R2b below the floor but WITH an attack (rise >= 3 dB)                                                           -> flag only (could be real)
  R3 low note (<= C4) with an attack whose octave above has >= 5 dB more new energy than its own pitch               -> flag only, fix = the octave up
usage: guards.py NOTES_JSON MONO_WAV [--floor 51] [--apply OUT_JSON]"""
import argparse, json, sys
import numpy as np
NAMES=['C','C#','D','D#','E','F','F#','G','G#','A','A#','B']; nm=lambda m:f'{NAMES[int(m)%12]}{int(m)//12-1}'
def _rms(x,sr,t0,t1):
    i,j=int(max(t0,0)*sr),int(max(t1,0)*sr); s=x[i:j]
    return float(np.sqrt((s**2).mean())+1e-5) if len(s)>0 else 1e-5
def rise_db(x,sr,t):   return 20*np.log10(_rms(x,sr,t,t+.06)/_rms(x,sr,t-.10,t-.02))
def level_db(x,sr,t):  return 20*np.log10(_rms(x,sr,t,t+.10))
def strongest(x,sr,t,cents=0,lo=40,hi=88):
    """Pitch with the most NEW energy after the onset (frame at +40..+200 ms minus 0.6 x frame before)."""
    def spec(a,b):
        s=x[int(max(a,0)*sr):int(max(b,.05)*sr)]
        if len(s)<64: return None
        s=s*np.hanning(len(s)); return np.abs(np.fft.rfft(s,1<<16))
    S,B=spec(t+.04,t+.2),spec(t-.12,t-.02)
    if S is None: return None
    D=np.maximum(S-0.6*(B if B is not None else 0),0); fr=np.fft.rfftfreq(1<<16,1/sr)
    f1,f2=440*2**((lo-69)/12)*.9,440*2**((hi-69)/12)*1.1; m=(fr>f1)&(fr<f2)
    if not m.any(): return None
    f=fr[m][D[m].argmax()]; return int(round(69+12*np.log10(f/440)/np.log10(2)-cents/100))
def evaluate(notes,x,sr,floor=51,cents=0,lo=40,hi=88,quiet_db=20,attack_db=3):
    """Returns a list of dicts: i, t, name, action ('drop'|'flag'), rule, why, strongest (name of the pitch with the most new energy)."""
    out=[]
    if not notes: return out
    lv=[level_db(x,sr,n['t']) for n in notes]; med=float(np.median(lv))
    for i,n in enumerate(notes):
        r=rise_db(x,sr,n['t']); s=strongest(x,sr,n['t'],cents,lo,hi)
        base=dict(i=i,t=round(n['t'],3),name=nm(n['pitch']),strongest=nm(s) if s is not None else None,rise_db=round(r,1),level_db=round(lv[i],1))
        if i==0 and lv[0]<=med-quiet_db:
            out.append(dict(base,action='drop',rule='R1',why=f'first note is {med-lv[0]:.0f} dB under the median note level ({lv[0]:.0f} vs {med:.0f} dB): not a real pluck'))
        elif n['pitch']<floor:
            if r<attack_db: out.append(dict(base,action='drop',rule='R2',why=f'{nm(n["pitch"])} is below the stem floor {nm(floor)} and has no attack (rise {r:+.1f} dB): a ring/tail, not a pluck'))
            else: out.append(dict(base,action='flag',rule='R2b',why=f'{nm(n["pitch"])} is below the stem floor {nm(floor)} but has an attack (rise {r:+.1f} dB): check it by ear'))
    out+=octave_low(notes,x,sr,skip={f['i'] for f in out},cents=cents)
    return out
def band_db(x,sr,t,pitch,cents=0):
    """Level (dB) of the NEW energy (+40..+200 ms after the onset, minus 0.6 x the 100 ms before) within +-40 cents of `pitch`."""
    def sp(a,b):
        s=x[int(max(a,0)*sr):int(max(b,.05)*sr)]
        return None if len(s)<64 else np.abs(np.fft.rfft(s*np.hanning(len(s)),1<<16))
    S,B=sp(t+.04,t+.2),sp(t-.12,t-.02)
    if S is None: return -180.
    D=np.maximum(S-0.6*(B if B is not None else 0),0); fr=np.fft.rfftfreq(1<<16,1/sr)
    f=440*2**((pitch-69)/12+cents/1200); m=(fr>f*2**(-40/1200))&(fr<f*2**(40/1200))
    return float(20*np.log10((D[m].max() if m.any() else 0)+1e-9))
def octave_low(notes,x,sr,skip=(),cents=0,max_pitch=60,gain_db=5,attack_db=3):
    """R3 (flag only): a LOW note (pitch <= max_pitch) with a real attack whose octave above carries >= gain_db more new energy than its own pitch
    is probably an octave too low. test song A guitar stem: all 7 notes it flags were moved up that octave by the user (it covers only 7 of the 18 notes that needed moving, so it is a hint, not a fix; the real fix is giving --lo/--hi the true register).
    test song B (mandolin): only 2 such notes (so no real test); the same energy signal on HIGHER notes there was a false alarm 87% of the time, hence the pitch gate."""
    out=[]
    for i,n in enumerate(notes):
        if i in skip or n['pitch']>max_pitch: continue
        r=rise_db(x,sr,n['t'])
        if r<attack_db: continue
        d1=band_db(x,sr,n['t'],n['pitch']+12,cents)-band_db(x,sr,n['t'],n['pitch'],cents)
        if gain_db<=d1<100: out.append(dict(i=i,t=round(n['t'],3),name=nm(n['pitch']),strongest=None,rise_db=round(r,1),level_db=round(level_db(x,sr,n['t']),1),action='flag',rule='R3',fix=nm(n['pitch']+12),
            why=f'{nm(n["pitch"])} has {d1:.0f} dB more new energy at {nm(n["pitch"]+12)} than at its own pitch: probably an octave too low (suggest {nm(n["pitch"]+12)})'))
    return out
def apply(notes,findings):
    drop={f['i'] for f in findings if f['action']=='drop'}
    keep=[n for i,n in enumerate(notes) if i not in drop]
    for k,n in enumerate(keep): n['id']=k
    return keep,[notes[i] for i in sorted(drop)]
if __name__=='__main__':
    ap=argparse.ArgumentParser(); ap.add_argument('notes'); ap.add_argument('wav'); ap.add_argument('--floor',type=int,default=51); ap.add_argument('--apply'); a=ap.parse_args()
    sys.path.insert(0,__import__('os').path.dirname(__import__('os').path.abspath(__file__)))
    import merge_doubles
    d=json.load(open(a.notes)); x,sr=merge_doubles.load_wav(a.wav); notes=sorted(d['notes'],key=lambda n:n['t'])
    F=evaluate(notes,x,sr,a.floor,cents=d.get('tuning_cents',0))
    for f in F: print(f"{f['t']:7.3f}s {f['action'].upper():5s} {f['rule']:3s} {f['name']:4s} (most new energy at {f['strongest']})  {f['why']}")
    print(f'{sum(f["action"]=="drop" for f in F)} to drop, {sum(f["action"]=="flag" for f in F)} to flag, of {len(notes)} notes')
    if a.apply:
        keep,dropped=apply(notes,F); d['notes']=keep; json.dump(d,open(a.apply,'w'),indent=1); print('wrote',a.apply,len(keep),'notes; dropped',[(round(n['t'],3),nm(n['pitch'])) for n in dropped])
