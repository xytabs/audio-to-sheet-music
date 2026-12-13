#!/usr/bin/env python3
"""Mark probable duplicate notes (one pluck detected at two octaves). Reports and marks; NEVER deletes. numpy only.
usage: near_duplicates.py NOTES_JSON MONO_WAV [--gap 0.25] [--instrument guitar|mandolin] [--mark OUT_JSON]
What counts: two notes exactly 12 semitones apart, onsets within --gap seconds (default 0.25).
EVIDENCE (hand-corrected notes vs the automatic ones; two songs, so treat the thresholds as defaults, not laws):
  * THAT a pair holds an extra note is well supported: test song B (mandolin): 71% of 35 pairs had a member deleted (19% of all notes were);
    test song A guitar: 14 of 14 pairs (43% of all notes were).  In 29% (test song B) of pairs both were real.
  * WHICH one is the extra depends on the instrument/register, and this is the weak part (one song each):
      mandolin (test song B): the HIGHER note was the extra in 16 of 18 pairs where exactly one was deleted (an overtone detected as a note);
        'likely' = the higher one also has the weaker loudness attack (12 of 16 deleted, 4 kept); otherwise 'maybe'.
      guitar stem (test song A): the LOWER note was the extra in 14 of 14 pairs (the scorer picks the octave below when the fundamental is weak);
        'likely' always for the lower one. These 14 are the same notes the rule was derived from, so it is NOT an independent test.
    An energy rule ("drop the member with less energy at its own pitch") was tried and failed on test song B (3 of 18). Rejected.
  * Rejected as duplicate signals: same pitch repeated without a new attack (70% were real on test song B), one-semitone neighbours (92-100% real).
Writes into each marked note:  dup = {kind:'likely'|'maybe', other_t, other_name, msg}.  The corrector page outlines them. Not ear-verified."""
import argparse, json, os, sys
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import guards
nm=guards.nm
def find(notes,x,sr,gap=0.25,instrument='mandolin'):
    """Returns (notes sorted by time, pairs). Each pair: drop=index of the suggested extra note, keep=its partner, likely=bool."""
    N=sorted(notes,key=lambda n:n['t'])
    for n in N: n['_r']=guards.rise_db(x,sr,n['t'])
    out=[]
    for i in range(len(N)):
        for j in range(i+1,len(N)):
            if N[j]['t']-N[i]['t']>gap: break
            if abs(N[i]['pitch']-N[j]['pitch'])!=12: continue
            hi,lo=(i,j) if N[i]['pitch']>N[j]['pitch'] else (j,i)
            if instrument=='guitar': drop,keep,likely=lo,hi,True
            else: drop,keep,likely=hi,lo,N[hi]['_r']<N[lo]['_r']
            out.append(dict(hi=hi,lo=lo,drop=drop,keep=keep,likely=likely,dt=round(abs(N[j]['t']-N[i]['t']),3),instrument=instrument))
    return N,out
def mark(N,pairs):
    """Sets n['dup'] on the suggested extra note of each pair (a 'likely' mark wins over a 'maybe'); removes the temporary '_r'."""
    for n in N: n.pop('dup',None)
    for p in pairs:
        a,b=p['drop'],p['keep']
        why=('the lower note of an octave pair is usually the extra one in a separated guitar stem (the scorer picks the octave below when the fundamental is weak)' if p['instrument']=='guitar'
             else (f"this higher one has the weaker attack ({N[a]['_r']:+.0f} dB vs {N[b]['_r']:+.0f} dB), so it is probably an overtone detected as a note" if p['likely']
                   else 'the higher note of an octave pair is often an overtone, but its attack is not weaker here: listen to decide which is real'))
        d=dict(kind='likely' if p['likely'] else 'maybe',other_t=round(N[b]['t'],3),other_name=nm(N[b]['pitch']),
               msg=f"{nm(N[a]['pitch'])} sits an octave from {nm(N[b]['pitch'])} at {N[b]['t']:.3f}s ({p['dt']*1000:.0f} ms apart): probably one pluck detected twice; {why}")
        if 'dup' not in N[a] or (d['kind']=='likely' and N[a]['dup']['kind']!='likely'): N[a]['dup']=d
    for n in N: n.pop('_r',None)
    return N
def mark_notes(notes,x,sr,gap=0.25,instrument='mandolin'):
    N,P=find(notes,x,sr,gap,instrument); mark(N,P); return P
if __name__=='__main__':
    import merge_doubles
    ap=argparse.ArgumentParser(); ap.add_argument('notes'); ap.add_argument('wav'); ap.add_argument('--gap',type=float,default=0.25); ap.add_argument('--instrument',choices=['guitar','mandolin']); ap.add_argument('--mark'); a=ap.parse_args()
    d=json.load(open(a.notes)); x,sr=merge_doubles.load_wav(a.wav)
    inst=a.instrument or ('guitar' if min(d.get('instrument',{}).get('open',[55]))<=45 else 'mandolin')
    N,P=find(d['notes'],x,sr,a.gap,inst)
    print(f'{len(N)} notes ({inst} rules), {len(P)} octave pair(s) within {a.gap}s:')
    for p in P:
        h,l,dr=N[p['hi']],N[p['lo']],N[p['drop']]
        print(f"  {min(h['t'],l['t']):7.3f}s  {nm(l['pitch']):4s}@{l['t']:.3f} (rise {l['_r']:+5.1f} dB) + {nm(h['pitch']):4s}@{h['t']:.3f} (rise {h['_r']:+5.1f} dB) -> {'LIKELY' if p['likely'] else 'maybe '}: extra is probably {nm(dr['pitch'])}@{dr['t']:.3f}")
    if a.mark:
        mark(N,P); d['notes']=N; json.dump(d,open(a.mark,'w'),indent=1); print('wrote',a.mark,'with',sum('dup' in n for n in N),'note(s) marked (none deleted)')
    else:
        for n in N: n.pop('_r',None)
