"""Three independent estimators per onset (harmonic-support, flat-template NNLS, basic-pitch) -> votes."""
import numpy as np, tx, hs, ptcfg
from scipy.optimize import nnls
def bp_notes_file(path):
    from basic_pitch.inference import predict
    _,_,ev=predict(path,onset_threshold=0.4,frame_threshold=0.25,minimum_note_length=60,minimum_frequency=80,maximum_frequency=1700,melodia_trick=True)
    return [dict(start=float(s),end=float(e),pitch=int(p),amp=float(a)) for s,e,p,a,_ in ev]
def bp_notes(y,tmp):
    import soundfile as sf; sf.write(tmp,y,tx.SR); return bp_notes_file(tmp)
def analyze(y,bp,delta=0.06):
    S=tx.stft_mag(y); ons,_=tx.onsets(y,delta=delta); A=tx.templates(decay=0.4); rows=[]
    for t in ons:
        r=tx.attack(S,t)
        if r.max()<=0: continue
        hsn=[m for m,_ in hs.pick(r)]
        x,_=nnls(A,r); nn=[int(tx.MIDI[j]) for j in np.argsort(-x)[:2] if x[j]>=0.35*x.max()]
        bpn=sorted(set(n['pitch'] for n in bp if abs(n['start']-t)<=0.07 and n['pitch']>=ptcfg.LO))
        votes={}
        for src,lst in (('hs',hsn),('nn',nn),('bp',bpn)):
            for m in lst: votes.setdefault(int(m),set()).add(src)
        rows.append(dict(t=float(t),hs=hsn,nn=nn,bp=bpn,votes={k:sorted(v) for k,v in votes.items()}))
    return rows
def tiers(rows):
    """Tier A = all 3 agree on the exact pitch (97% right on synthetic controls). Tier B = most votes (ties: hs, nn) - about half right."""
    notes=[]
    for r in rows:
        v=r['votes']
        if not v: continue
        full=sorted(p for p,s in v.items() if len(s)==3)
        if full:
            for p in full: notes.append(dict(t=round(r['t'],3),pitch=p,tier='A',alts=[]))
        else:
            order=sorted(v,key=lambda p:(len(v[p]),'hs' in v[p],'nn' in v[p]),reverse=True)
            notes.append(dict(t=round(r['t'],3),pitch=order[0],tier='B',alts=[int(a) for a in order[1:3]]))
    ts=sorted(set(n['t'] for n in notes))
    for n in notes:
        nx=[t for t in ts if t>n['t']+0.01]; n['dur']=round(min(0.5,(nx[0]-n['t']) if nx else 0.5),3)
    return notes
