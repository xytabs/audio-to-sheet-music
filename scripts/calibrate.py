#!/usr/bin/env python3
"""Calibrate the tiers on synthetic plucks of KNOWN pitch (3 timbres) so claims like '97% right' are measured, not assumed.
usage: PT_LO=55 python calibrate.py     -> prints accuracy of tier A (all agree) and tier B (fallback) on add / karplus-strong / weak-fundamental timbres.
Always run this (or at least trust its numbers) before believing any pitch scorer; an uncalibrated scorer once blamed a correct tab."""
import numpy as np, os, sys, tempfile
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import tx, cons
from scipy.signal import resample_poly
SR=tx.SR
def pluck(m,dur,kind,rng):
    f0=440*2**((m-69+tx.TUN)/12); n=int(dur*SR); t=np.arange(n)/SR
    if kind=='ks':   # Karplus-Strong at 4x oversampling (integer delay would detune it), block-vectorised
        N=max(4,int(round(SR*4/f0-0.5))); nb=int(dur*SR*4)//N+2; b=np.zeros((nb,N)); b[0]=rng.uniform(-1,1,N)*np.hanning(N)**0.3
        for k in range(1,nb):
            ext=np.concatenate([[b[k-1][-1] if k>1 else 0.0],b[k-1]]); b[k]=0.9993*0.5*(ext[1:]+ext[:-1])
        return resample_poly(b.reshape(-1)[:int(dur*SR*4)],1,4)[:n]
    prof=[0.25,1.0,0.9,0.6,0.4,0.3,0.2,0.15] if kind=='weak' else [1/h for h in range(1,13)]
    y=np.zeros(n)
    for h,a in enumerate(prof,1):
        if h*f0<SR/2*0.9: y+=a*np.sin(2*np.pi*h*f0*t+rng.uniform(0,6.28))*np.exp(-t*(1.6+0.9*h) if kind=='add' else -t*(1.4+0.7*h))
    return y*np.minimum(1,t/0.003)
def main(seeds=(21,22),scale=None):
    scale=scale or [m for m in (64,66,68,69,71,73,75,76,78,80,81,83) if tx.MIDI[0]<=m<=tx.MIDI[-1]]
    tier={'A':[0,0],'B':[0,0]}; pcb=[0,0]
    for seed in seeds:
        for kind in ('add','ks','weak'):
            rng=np.random.default_rng(seed); t=0.2; notes=[]
            while t<16: notes.append((t,int(rng.choice(scale)))); t+=0.18+rng.uniform(-0.02,0.02)
            y=np.zeros(int((t+1)*SR))
            for t0,m in notes:
                p=pluck(m,2.5,kind,rng); i=int(t0*SR); e=min(len(y),i+len(p)); y[i:e]+=p[:e-i]*rng.uniform(0.6,1)
            y=y/np.max(np.abs(y))*0.5; tmp=os.path.join(tempfile.mkdtemp(),'s.wav'); 
            import soundfile as sf; sf.write(tmp,y,SR)
            nn=cons.tiers(cons.analyze(y,cons.bp_notes_file(tmp))); truth=np.array([t for t,_ in notes]); tm=dict(notes)
            for n in nn:
                k=np.argmin(np.abs(truth-n['t']))
                if abs(truth[k]-n['t'])>0.05: continue
                m=tm[truth[k]]; tier[n['tier']][0]+=1; tier[n['tier']][1]+=(n['pitch']==m)
                if n['tier']=='B': pcb[0]+=1; pcb[1]+=((n['pitch']-m)%12==0)
    for k,(n,c) in tier.items(): print(f'tier {k}: {c}/{n} exact = {c/max(n,1):.0%}')
    print(f'tier B pitch-class right: {pcb[1]}/{pcb[0]} = {pcb[1]/max(pcb[0],1):.0%}   (expected on mandolin-range synth: A ~97%, B ~56% / ~79%)')
if __name__=='__main__': main()
