"""Harmonic-support pitch scorer: a candidate scores by how many of its first 6 partials show in the (log-compressed) attack spectrum.
Missing partials are penalised and out-of-range ones count 0.3, so an overtone can't win over the true (lower) fundamental."""
import numpy as np, tx
import ptcfg
F=tx.FREQS; DF=tx.SR/tx.NFFT; MIDI=tx.MIDI; H=6; OUT=0.3; TIE=0.04
def f0_of(m): return 440*2**((m-69+tx.TUN)/12)
WIN={}
for m in MIDI:
    for h in range(1,H+1):
        f=h*f0_of(m)*np.sqrt(1+1e-4*h*h)
        if f>5500: continue
        w=max(1.0,0.012*f/DF); WIN[(m,h)]=(int(np.floor(f/DF-w)),int(np.ceil(f/DF+w))+1)
def compress(r,floor_db=40): return np.clip(1+20*np.log10(r/(r.max()+1e-12)+1e-6)/floor_db,0,1)
def scores(c):
    S=np.zeros(len(MIDI)); fund=np.zeros(len(MIDI))
    for j,m in enumerate(MIDI):
        v=[OUT if (m,h) not in WIN else c[WIN[(m,h)][0]:WIN[(m,h)][1]].max() for h in range(1,H+1)]
        S[j]=np.mean(v); fund[j]=v[0]
    return S,fund
def explain(c,m,nh=4):
    c=c.copy()
    for h in range(1,nh+1):
        if (m,h) in WIN: lo,hi=WIN[(m,h)]; c[lo:hi]=0
    return c
def pick(r,thr1=0.40,thr2=0.60,fund_min=0.30,maxn=2):
    if r.max()<=0: return []
    c=compress(r); out=[]
    for k in range(maxn):
        S,fund=scores(c); ok=fund>=fund_min
        if not ok.any(): break
        best=np.max(np.where(ok,S,-1)); j=int(np.where(ok&(S>=best-TIE))[0][0])   # lowest pitch within TIE of best
        if S[j]<(thr1 if k==0 else thr2): break
        out.append((int(MIDI[j]),float(S[j]))); c=explain(c,MIDI[j])
    return out
