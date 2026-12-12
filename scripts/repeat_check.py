#!/usr/bin/env python3
"""Use repeated figures to question single notes. Fingerpicked music repeats a short figure; if a note disagrees with every other
repeat of the same figure (same timing, same other notes), it is a suspect, and the repeats' pitch is the suggestion.
usage: repeat_check.py NOTES_JSON [--len 4] [--tol 0.06] [--section 0 13.5] [--json out.json]
Only proposes; never edits. Exact-index alignment: a missed or extra note inside a figure hides that figure (see limits in SKILL.md).
Plain python3 is enough."""
import argparse, json
NAMES=['C','C#','D','D#','E','F','F#','G','G#','A','A#','B']; nm=lambda m:f'{NAMES[m%12]}{m//12-1}'
def sure(n): return n.get('tier')=='A' or bool(n.get('checked'))
def proposals(notes,L=4,tol=0.06):
    """Return list of dicts for notes whose pitch is contradicted by repeats of the figure around them."""
    P=[n['pitch'] for n in notes]; T=[n['t'] for n in notes]; N=len(notes)
    G=[T[i+1]-T[i] for i in range(N-1)]
    def timing_ok(s,s2): return all(abs(G[s+k]-G[s2+k])<=tol for k in range(L-1))
    votes=[dict() for _ in range(N)]          # votes[m][pitch] = set of source note indices that propose it (or support it)
    for s in range(0,N-L+1):
        for s2 in range(0,N-L+1):
            if abs(s-s2)<L: continue
            if not timing_ok(s,s2): continue
            diff=[k for k in range(L) if P[s+k]!=P[s2+k]]
            if len(diff)==0:
                for k in range(L): votes[s+k].setdefault(P[s2+k],set()).add(s2+k)
            elif len(diff)==1:
                k=diff[0]; votes[s+k].setdefault(P[s2+k],set()).add(s2+k)     # all other notes agree, this one differs
    out=[]
    for m in range(N):
        v=votes[m]
        if not v: continue
        cur=len(v.get(P[m],()))
        best=max(v,key=lambda q:(len(v[q]),sure(notes[min(v[q])]) if v[q] else 0)); nb=len(v[best])
        if best==P[m] or nb<=cur: continue
        # thresholds from calibrate_repeats.py (synthetic): 4+ repeats agree -> ~95-99% right; 3 -> ~90% (unsure note) / ~58% (sure note);
        # 2 -> ~49% (listen first); 1 -> 5-25% (ignored).
        if sure(notes[m]):
            if not (nb>=4 and cur==0): continue
            conf='medium (note is tier A / confirmed, but 4+ repeats disagree)'
        elif nb>=4 and cur<=1 or (nb>=3 and cur==0): conf='strong'
        elif nb==2 and cur==0: conf='weak: listen first (about half right in tests)'
        else: continue
        kind='octave' if (best-P[m])%12==0 else ('semitone' if abs(best-P[m])<=2 else 'other')
        out.append(dict(i=m,t=T[m],pitch=P[m],name=nm(P[m]),suggest=best,suggest_name=nm(best),kind=kind,votes_for_suggestion=nb,votes_for_current=cur,
                        current_is_sure=sure(notes[m]),confidence=conf,in_alts=best in notes[m].get('alts',[]),sources=sorted(v[best])))
    return out
if __name__=='__main__':
    ap=argparse.ArgumentParser(); ap.add_argument('notes'); ap.add_argument('--len',type=int,default=4); ap.add_argument('--tol',type=float,default=0.06)
    ap.add_argument('--section',type=float,nargs=2); ap.add_argument('--json'); a=ap.parse_args()
    notes=json.load(open(a.notes))['notes']
    if a.section: notes=[n for n in notes if a.section[0]<=n['t']<a.section[1]]
    pr=proposals(notes,a.len,a.tol); print(f'{len(notes)} notes, figure length {a.len}, timing tolerance {a.tol}s -> {len(pr)} suggestion(s)')
    for p in pr:
        print(f"  {p['t']:7.3f}s  {p['name']:4s} -> {p['suggest_name']:4s} [{p['kind']}] {p['votes_for_suggestion']} repeat(s) say {p['suggest_name']}, {p['votes_for_current']} say {p['name']}; {p['confidence']}"+('; it is also one of the estimators\' alternatives' if p['in_alts'] else ''))
    if a.json: json.dump(pr,open(a.json,'w'),indent=1)
