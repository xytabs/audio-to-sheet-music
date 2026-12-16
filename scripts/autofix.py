#!/usr/bin/env python3
"""Self-correction pass run by transcribe.py after the guards. Applies ONLY fixes whose evidence the skill has measured as reliable; everything else stays a flag.
  F1 octave-low guard R3 (guards.octave_low): >=5 dB more new energy an octave up on a low note with a real attack -> move up an octave. test song A: 7 of 7 right (covers only 7 of 18 needed).
  F2 STRONG repeat suggestion (repeat_check.proposals): 3-4+ repeats of the same figure agree and the note was a guess (tier B) -> take the repeats' pitch (~95% right on exact repeats, ~82% with 5% variation).
  F3 pitch outside [lo, hi] -> nearest octave inside it.
NOT applied (left for the ear): weak (2-repeat) suggestions, out-of-key notes, low notes with an attack and no octave evidence (R2b), 'outlier' flags, deletions.
Each fixed note keeps its old pitch in `alts`, gets tier 'B', `autofix` = {rule, from, why}, and is never marked checked. Not ear-verified; thresholds come from the earlier clips.
usage (library): fix(notes, x, sr, cents, lo, hi) -> (notes, log)"""
import guards, repeat_check
NAMES=['C','C#','D','D#','E','F','F#','G','G#','A','A#','B']; nm=lambda m:f'{NAMES[int(m)%12]}{int(m)//12-1}'
def _set(n,new,rule,why):
    old=n['pitch']; alts=[p for p in n.get('alts',[]) if p!=new]
    if old not in alts: alts.append(old)
    n.update(pitch=new,tier='B',alts=alts,autofix=dict(rule=rule,**{'from':old},why=why))
    return dict(t=round(n['t'],3),old=nm(old),new=nm(new),rule=rule,why=why)
def fix(notes,x,sr,cents=0,lo=40,hi=88):
    log=[]
    for n in notes:                                                       # F3
        p=n['pitch']
        if p<lo or p>hi:
            q=p
            while q<lo: q+=12
            while q>hi: q-=12
            if lo<=q<=hi: log.append(_set(n,q,'F3',f'{nm(p)} is outside the range {nm(lo)}-{nm(hi)}'))
    for f in guards.octave_low(notes,x,sr,cents=cents):                   # F1
        n=notes[f['i']]
        if 'autofix' in n or n['pitch']+12>hi: continue
        log.append(_set(n,n['pitch']+12,'F1',f['why']))
    for p in repeat_check.proposals(notes):                               # F2 (after F1, so repeats see the corrected octaves)
        n=notes[p['i']]
        if p['confidence']!='strong' or 'autofix' in n or not(lo<=p['suggest']<=hi): continue
        log.append(_set(n,p['suggest'],'F2',f"{p['votes_for_suggestion']} repeats of the same figure say {p['suggest_name']}, {p['votes_for_current']} say {p['name']}"))
    return notes,log
