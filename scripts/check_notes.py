#!/usr/bin/env python3
"""Sanity-check a transcription: (1) is each note in the song's key?  (2) can each note really be played on the instrument?
usage: check_notes.py NOTES_JSON [--open 55,62,69,76] [--maxfret 17] [--key auto|E|F#m] [--section 0 13.5] [--json flags.json]
Defaults are a mandolin (G3 D4 A4 E5). If notes.json has an `instrument` block it is used. Only reports; never edits notes.
Plain python3 + numpy is enough."""
import argparse, json, os, sys
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import numpy as np
NAMES=['C','C#','D','D#','E','F','F#','G','G#','A','A#','B']; nm=lambda m:f'{NAMES[m%12]}{m//12-1}'
KS_MAJ=[6.35,2.23,3.48,2.33,4.38,4.09,2.52,5.19,2.39,3.66,2.29,2.88]; KS_MIN=[6.33,2.68,3.52,5.38,2.60,3.53,2.54,4.75,3.98,2.69,3.34,3.17]
MAJ=[0,2,4,5,7,9,11]; MIN=[0,2,3,5,7,8,10]
def weights(notes):
    return np.array([(2.0 if (n.get('tier')=='A' or n.get('checked')) else 1.0)*min(max(n.get('dur',0.2),0.1),0.6) for n in notes])
def estimate_key(notes):
    """Weighted pitch-class histogram -> best of 24 keys (Krumhansl profiles). Returns dict with tonic, mode, scale pcs, in-key share, runner-up."""
    h=np.zeros(12); w=weights(notes)
    for n,x in zip(notes,w): h[n['pitch']%12]+=x
    res=[]
    for t in range(12):
        for mode,prof,sc in (('major',KS_MAJ,MAJ),('minor',KS_MIN,MIN)):
            r=np.corrcoef(h,np.roll(prof,t))[0,1]; pcs={(t+s)%12 for s in sc}
            res.append((r,t,mode,pcs,float(sum(h[p] for p in pcs)/h.sum())))
    res.sort(key=lambda x:-x[0]); r,t,mode,pcs,share=res[0]
    return dict(tonic=t,mode=mode,name=f'{NAMES[t]} {mode}',pcs=sorted(pcs),share=share,corr=float(r),runner_up=f'{NAMES[res[1][1]]} {res[1][2]}',runner_corr=float(res[1][0]),hist=h/h.sum())
def parse_key(s):
    s=s.strip().replace('♭','b').replace('♯','#'); minor=s.endswith('m') and len(s)>1; tn=s[:-1] if minor else s
    tn=tn[0].upper()+tn[1:]; FL={'Db':'C#','Eb':'D#','Gb':'F#','Ab':'G#','Bb':'A#'}; tn=FL.get(tn,tn)      # flat names (Eb, Bb, ...) are accepted as their sharp spelling
    if tn not in NAMES: raise SystemExit(f'--key {s!r}: use a note name like E, F#, Eb, Bb, optionally followed by m for minor (Em, F#m)')
    t=NAMES.index(tn); sc=MIN if minor else MAJ
    return dict(tonic=t,mode='minor' if minor else 'major',name=f'{tn} {"minor" if minor else "major"}',pcs=sorted((t+x)%12 for x in sc))
def positions(p,OPEN,maxf): return [(s,p-o) for s,o in enumerate(OPEN) if 0<=p-o<=maxf]
def min_travel_fingering(ps,OPEN,maxf):
    """Dynamic programming: choose a (string,fret) per note minimising hand travel. OPEN is low->high. Returns list of (string,fret) or None."""
    opts=[positions(p,OPEN,maxf) for p in ps]; prev=None; T=[]
    for o in opts:
        if not o: T.append(None); continue
        cur=[]
        for s,f in o:
            base=0.25*f
            if prev is None: cur.append((base,(s,f),None)); continue
            b=None
            for c,(ps_,pf),_ in prev:
                mv=abs(f-pf) if (f>0 and pf>0) else 0.5*abs(f-pf); cost=c+base+0.6*mv+0.4*abs(s-ps_)
                if b is None or cost<b[0]: b=(cost,(s,f),(ps_,pf))
            cur.append(b)
        T.append(cur); prev=cur
        # unplayable notes reset the chain through None handled below
    # simple backtrack ignoring unplayable gaps (they restart the chain)
    out=[None]*len(ps); i=len(ps)-1
    while i>=0:
        if T[i] is None: i-=1; continue
        c=min(T[i],key=lambda x:x[0]); pos=c[1]; back=c[2]; out[i]=pos; j=i-1
        while j>=0 and T[j] is None: j-=1
        while j>=0:
            x=[y for y in T[j] if y[1]==back][0]; out[j]=x[1]; back=x[2]; k=j-1
            while k>=0 and T[k] is None: k-=1
            j=k
        break
    return out
def check(notes,OPEN,maxf,key,verbose=True):
    flags=[]; lo=min(OPEN); hi=max(OPEN)+maxf; P=[n['pitch'] for n in notes]
    def add(i,kind,msg,fix=None): flags.append(dict(i=i,t=notes[i]['t'],pitch=P[i],name=nm(P[i]),kind=kind,msg=msg,fix=fix))
    for i,n in enumerate(notes):
        p=P[i]; sure=n.get('tier')=='A' or n.get('checked')
        # ---- feasibility ----
        if not positions(p,OPEN,maxf):
            fixes=[q for q in (p+12,p-12,p+24,p-24) if positions(q,OPEN,maxf)]
            add(i,'IMPOSSIBLE',f'{nm(p)} is outside the instrument ({nm(lo)} to {nm(hi)}). Even a tier-A note can be wrong this way.',[nm(q) for q in fixes[:2]])
            continue
        pos=positions(p,OPEN,maxf); minfret=min(f for s,f in pos)
        if minfret>=12: add(i,'very high',f'{nm(p)} needs fret {minfret}+ on every string (playable but rare). Check it is not an overtone.')
        nb=[P[j] for j in range(max(0,i-6),min(len(P),i+7)) if j!=i]
        med=float(np.median(nb)) if nb else p
        if p-med>=10: add(i,'outlier high',f'{nm(p)} is {p-med:.0f} semitones above the surrounding notes (median {nm(int(round(med)))}): often a harmonic of a lower note.',[nm(p-12)] if positions(p-12,OPEN,maxf) else None)
        if med-p>=12: add(i,'outlier low',f'{nm(p)} is {med-p:.0f} semitones below the surrounding notes (median {nm(int(round(med)))}).')
        # ---- key ----
        if p%12 not in key['pcs']:
            alts=[a for a in n.get('alts',[]) if a%12 in key['pcs']]
            near=[q for q in (p-1,p+1) if q%12 in key['pcs'] and positions(q,OPEN,maxf)]
            add(i,'out of key',f'{nm(p)} is not in {key["name"]}'+(' (tier A / confirmed: could be a real passing note)' if sure else ' (probably a mis-pick)'),
                dict(alts_in_key=[nm(a) for a in alts],semitone_neighbours=[nm(q) for q in near]))
        # ---- speed / repeats ----
        if i>0:
            dt=n['t']-notes[i-1]['t']
            if P[i]==P[i-1] and (dt<0.1 or ((notes[i-1].get('dur') or 0.25)<=0.12 and dt<=(notes[i-1].get('dur') or 0.25)+0.03)): add(i,'double detection?',f'same pitch {dt*1000:.0f} ms after the previous note: probably one pluck (or a tremolo).')
    # ---- hand reach on the best fingering ----
    fing=min_travel_fingering(P,OPEN,maxf)
    for i in range(1,len(notes)):
        a,b=fing[i-1],fing[i]
        if a is None or b is None: continue
        dt=notes[i]['t']-notes[i-1]['t']
        if a[1]>0 and b[1]>0:
            span=abs(a[1]-b[1])
            if dt<0.12 and span>4 and a[0]!=b[0]: add(i,'hard reach',f'near-simultaneous notes {nm(P[i-1])}+{nm(P[i])} need a {span}-fret stretch on the best fingering.')
            elif dt<0.3 and span>6: add(i,'hard reach',f'{nm(P[i-1])}->{nm(P[i])} jumps {span} frets in {dt*1000:.0f} ms on the best fingering.')
    flags.sort(key=lambda f:(f['t'],f['kind']))
    return flags,fing
if __name__=='__main__':
    ap=argparse.ArgumentParser(); ap.add_argument('notes'); ap.add_argument('--open'); ap.add_argument('--maxfret',type=int); ap.add_argument('--key',default='auto')
    ap.add_argument('--section',type=float,nargs=2); ap.add_argument('--json'); ap.add_argument('--wav',help='mono.wav for the audio guards (default: mono.wav next to NOTES_JSON)'); ap.add_argument('--floor',type=int,help='stem floor (default 51 for guitar, 0 otherwise)'); a=ap.parse_args()
    d=json.load(open(a.notes)); inst=d.get('instrument',{})
    OPEN=[int(x) for x in a.open.split(',')] if a.open else inst.get('open',[55,62,69,76]); maxf=a.maxfret or inst.get('maxfret',17)
    notes=d['notes']
    if a.section: notes=[n for n in notes if a.section[0]<=n['t']<a.section[1]]
    key=estimate_key(notes) if a.key=='auto' else parse_key(a.key)
    print(f'{len(notes)} notes. Instrument range {nm(min(OPEN))}..{nm(max(OPEN)+maxf)} (open strings {" ".join(nm(o) for o in OPEN)}, frets 0-{maxf}).')
    if a.key=='auto':
        h=key['hist']; print(f'Key: {key["name"]}  (scale {" ".join(NAMES[p] for p in key["pcs"])}); {key["share"]*100:.0f}% of the note weight is in the scale. Runner-up {key["runner_up"]} (corr {key["runner_corr"]:.2f} vs {key["corr"]:.2f}).')
        print('Pitch-class share:  '+'  '.join(f'{NAMES[p]} {h[p]*100:.0f}%' for p in np.argsort(-h)[:9]))
        print('  A key is only a guess from the notes themselves. A relative major/minor shares the same scale notes; the choice of tonic is the weaker part.')
    flags,fing=check(notes,OPEN,maxf,key)
    import repeat_check as rc
    for p in rc.proposals(notes):
        flags.append(dict(i=p['i'],t=p['t'],pitch=p['pitch'],name=p['name'],kind='repeat disagrees',fix=[p['suggest_name']],
            msg=f"{p['name']} differs from {p['votes_for_suggestion']} repeat(s) of the same figure that say {p['suggest_name']} ({p['confidence']})"+(' - also one of the estimators\' alternatives' if p['in_alts'] else '')))
    wav=a.wav or os.path.join(os.path.dirname(os.path.abspath(a.notes)),'mono.wav')
    if os.path.exists(wav):
        import guards, merge_doubles
        xw,srw=merge_doubles.load_wav(wav); fl=a.floor if a.floor is not None else (51 if min(OPEN)<=45 else 0)
        for g in guards.evaluate(sorted(d['notes'],key=lambda n:n['t']),xw,srw,fl,cents=d.get('tuning_cents',0),lo=min(OPEN),hi=max(OPEN)+maxf):
            if a.section and not (a.section[0]<=g['t']<a.section[1]): continue
            flags.append(dict(i=g['i'],t=g['t'],pitch=0,name=g['name'],kind='guard '+g['action'],fix=([g['fix']] if g.get('fix') else None),msg=g['why']+('' if g.get('fix') else '. Not a replacement pitch: listen at this time.')))
    else: print(f'(no {wav}: audio guards skipped)')
    flags.sort(key=lambda f:(f['t'],f['kind']))
    kinds={}
    for f in flags: kinds.setdefault(f['kind'],[]).append(f)
    print(f'\n{len(flags)} flags:'+''.join(f'  {k}: {len(v)}' for k,v in kinds.items()) if flags else '\nNo flags.')
    for f in flags:
        fx=f['fix']
        if isinstance(fx,dict): fx='  -> in-key alternatives '+(', '.join(fx['alts_in_key']) or 'none listed')+'; semitone neighbours '+(', '.join(fx['semitone_neighbours']) or 'none')
        else: fx=f'  -> try {", ".join(fx)}' if fx else ''
        print(f"  {f['t']:7.3f}s  {f['kind']:18s} {f['msg']}{fx}")
    if a.json: json.dump(dict(key=key['name'],flags=flags),open(a.json,'w'),indent=1,default=str)
