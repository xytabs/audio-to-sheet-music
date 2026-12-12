#!/usr/bin/env python3
"""ASCII tab from notes.json, with an optional capo comparison.
usage: make_tab.py NOTES_JSON OUT.txt [--capo N | --compare] [--open 40,45,50,55,59,64 --names E,A,D,G,B,e] [--maxfret 17] [--section 0 13.5] [--key auto|E|F#m]
Columns are note order (extra dashes = pauses), numbers above = seconds. '?' = guess, '!' = outside the key. Fret numbers count from the capo.
--compare prints highest fret / notes above fret 5 / open-string notes / hand travel / string changes for capo 0-9 and exits.
Remember: capo n is the same shapes as transposing up n semitones; compare capos, then pick one."""
import argparse, json, os, sys
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import check_notes as ck
ap=argparse.ArgumentParser(); ap.add_argument('notes'); ap.add_argument('out',nargs='?'); ap.add_argument('--capo',type=int,default=0); ap.add_argument('--compare',action='store_true')
ap.add_argument('--open'); ap.add_argument('--names'); ap.add_argument('--maxfret',type=int); ap.add_argument('--section',type=float,nargs=2); ap.add_argument('--key',default='auto'); a=ap.parse_args()
d=json.load(open(a.notes)); inst=d.get('instrument',{}); OPEN=[int(x) for x in a.open.split(',')] if a.open else inst.get('open',[40,45,50,55,59,64])
NAMES=a.names.split(',') if a.names else (inst.get('names') or [ck.NAMES[o%12] for o in OPEN]); maxf=a.maxfret or inst.get('maxfret',17)
notes=d['notes']
if a.section: notes=[n for n in notes if a.section[0]<=n['t']<a.section[1]]
P=[n['pitch'] for n in notes]
if a.compare:
    print('capo | highest fret | notes above fret 5 | open-string notes | hand travel | string changes | unplayable')
    for c in range(0,10):
        f=ck.min_travel_fingering(P,[o+c for o in OPEN],maxf); ok=[p for p in f if p]
        if not ok: print(c,'none playable'); continue
        fr=[x[1] for x in ok]; tr=sum(abs(x[1]-y[1]) for x,y in zip(ok,ok[1:]) if x[1]>0 and y[1]>0)
        print(f"{c:4d} | {max(fr):12d} | {sum(v>5 for v in fr):18d} | {sum(v==0 for v in fr):17d} | {tr:11d} | {sum(x[0]!=y[0] for x,y in zip(ok,ok[1:])):14d} | {len(f)-len(ok)}")
    sys.exit()
key=ck.estimate_key(notes) if a.key=='auto' else ck.parse_key(a.key)
fing=ck.min_travel_fingering(P,[o+a.capo for o in OPEN],maxf); ns=len(OPEN)
cols=[]; tp=None
for n,pf in zip(notes,fing):
    if tp is not None: cols+=[None]*max(0,min(int(round((n['t']-tp-0.185)/0.185)),3))
    cols.append((n,pf)); tp=n['t']
used=sorted({c[1][0] for c in cols if c and c[1]},reverse=True); out=[]; i=0     # high string on top
while i<len(cols):
    j=min(len(cols),i+16); k=j
    for q in range(j-1,i+6,-1):
        if cols[q] is None: k=q+1; break
    ch=cols[i:k]; i=k; tl=['   ']*len(ch)
    for q,c in enumerate(ch):
        if c and (q==0 or ch[q-1] is None): tl[q]=f"{c[0]['t']:.1f}".ljust(3)
    out.append('   '+''.join(tl))
    for s in sorted(used,reverse=True):
        r=NAMES[s].rjust(1)+'|'
        for c in ch: r+='---' if (c is None or not c[1] or c[1][0]!=s) else (f"-{c[1][1]}-" if c[1][1]<10 else f"{c[1][1]}-")
        out.append(r+'|')
    out.append('   '+''.join('   ' if c is None else ck.nm(c[0]['pitch']).ljust(3) for c in ch))
    out.append('   '+''.join('   ' if c is None else ('!!!' if c[0]['pitch']%12 not in key['pcs'] else (' ? ' if c[0].get('tier')=='B' and not c[0].get('checked') else '   ')) for c in ch)); out.append('')
hdr=(f"Key {key['name']} (estimated from the notes). Strings {' '.join(reversed(NAMES))}, CAPO {a.capo or 'none'}. Fret numbers count from the capo (0 = open string).\n"
"Numbers above = seconds. Spacing is approximate (one column per note, extra dashes = pauses). '?' = guess, '!' = outside the key (probably wrong).\n\n")
txt=hdr+'\n'.join(out); open(a.out,'w').write(txt) if a.out else None; print(txt)
