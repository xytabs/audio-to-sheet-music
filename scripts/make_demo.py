#!/usr/bin/env python3
"""Demo video of a transcription: scrolling-free tab (time-proportional) + playhead + a synth of the notes, optionally with the real recording on the left channel.
usage: make_demo.py NOTES_JSON OUT.mp4 [--section 0 13.5] [--open 55,62,69,76 --names G,D,A,E] [--capo 0] [--maxfret 17]
                    [--stem audio.mp3] [--cents auto|N] [--key auto|E|F#m] [--title TEXT] [--format landscape|shorts] [--no-endcard]
                    [--sound synth|guitar] [--soundfont file.sf2] [--program 25]
Defaults: mandolin. Guitar standard tuning: --open 40,45,50,55,59,64 --names E,A,D,G,B,e (--capo N shifts the fret numbers).
Colours (no on-screen legend): green = tier A / confirmed, amber = guess (?), red = outside the key (!), grey 'x' = cannot be played on this instrument.
Run with python (needs numpy, scipy, soundfile, Pillow, ffmpeg)."""
import argparse, json, os, subprocess, sys
import numpy as np, soundfile as sf
from PIL import Image, ImageDraw, ImageFont
from scipy.signal import resample_poly, butter, sosfilt
sys.path.insert(0,os.path.dirname(os.path.abspath(__file__)))
import check_notes as ck
ap=argparse.ArgumentParser(); ap.add_argument('notes'); ap.add_argument('out'); ap.add_argument('--section',type=float,nargs=2)
ap.add_argument('--open'); ap.add_argument('--names'); ap.add_argument('--capo',type=int,default=0); ap.add_argument('--maxfret',type=int)
ap.add_argument('--stem'); ap.add_argument('--cents',default='auto'); ap.add_argument('--key',default='auto'); ap.add_argument('--title')
ap.add_argument('--format',choices=['landscape','shorts'],default='landscape',help='landscape 1280x720, or shorts = vertical 1080x1920 (YouTube Shorts / Reels / TikTok)')
ap.add_argument('--brand',default='xytabs',help='name shown on the outro (xytabs is drawn as the xytabs.com logo)'); ap.add_argument('--site',default='xytabs.com',help='website shown on the outro; empty for none')
ap.add_argument('--sound',choices=['synth','guitar'],default='synth',help='synth = built-in plucked string; guitar = recorded samples from a SoundFont')
ap.add_argument('--soundfont',help='.sf2 file for --sound guitar (default: FluidR3_GM)'); ap.add_argument('--program',type=int,default=25,help='General MIDI program: 24 nylon, 25 steel guitar')
ap.add_argument('--marks',help='JSON list of {t0,t1,label,color:[r,g,b]} (song seconds): coloured bands with a label behind the tab rows, e.g. to show repeating sections')
ap.add_argument('--layout',help='JSON {rowlen, rows_per_page, segments:[{t0,t1,reps,label,color}]}: repeat layout (vertical format only). A segment that repeats back to back (reps>1) is drawn once, as its own row(s) with an xN badge, and the playhead loops through it while the audio plays on')
ap.add_argument('--no-endcard',action='store_true',help='do not append the animated outro'); a=ap.parse_args()
d=json.load(open(a.notes)); inst=d.get('instrument',{})
OPEN=[int(x) for x in a.open.split(',')] if a.open else inst.get('open',[55,62,69,76])          # low -> high
NAMES_S=a.names.split(',') if a.names else (inst.get('names') or [ck.NAMES[o%12] for o in OPEN]); maxf=a.maxfret or inst.get('maxfret',17)
cents=float(d.get('tuning_cents',0)) if a.cents=='auto' else float(a.cents)
notes=d['notes']; t0,t1=a.section if a.section else (0,max(n['t'] for n in notes)+0.5); notes=[n for n in notes if t0<=n['t']<t1]
key=ck.estimate_key(notes) if a.key=='auto' else ck.parse_key(a.key)
OPENc=[o+a.capo for o in OPEN]                       # fret 0 = open string with the capo on
fing=ck.min_travel_fingering([n['pitch'] for n in notes],OPENc,maxf)
# display order: highest string on top
ns=len(OPEN); disp=lambda s:ns-1-s
ev=[]
for n,pf in zip(notes,fing):
    k='ok' if n['pitch']%12 in key['pcs'] else 'bad'
    if k=='ok' and n.get('tier')=='B' and not n.get('checked'): k='unc'
    ev.append(dict(t=n['t']-t0,pf=pf,name=ck.nm(n['pitch']),k=k))
bad=[e for e in ev if e['pf'] is None]
if bad: print('WARNING: not playable on this instrument/capo:',[(round(e['t']+t0,2),e['name']) for e in bad])
# ---------- synth: Karplus-Strong pluck, 4x oversampled so the pitch is exact ----------
SR=44100; OS=4; rng=np.random.default_rng(7)
def pluck(m,dur=3.0,pos=0.18):
    f0=440*2**((m-69+cents/100)/12); sr2=SR*OS; N=int(round(sr2/f0-0.5))
    exc=rng.uniform(-1,1,N); exc=sosfilt(butter(1,0.45*0.55,output='sos'),exc); k=max(1,int(round(pos*N))); exc=exc-np.concatenate([np.zeros(k),exc[:-k]])
    t60=3.4-0.9*np.log2(f0/110)/3; g=10**(-3/(max(t60,0.8)*f0)); nb=int(dur*sr2)//N+2; b=np.zeros((nb,N)); b[0]=exc
    for i in range(1,nb):
        ext=np.concatenate([[b[i-1][-1] if i>1 else 0.0],b[i-1]]); b[i]=g*0.5*(ext[1:]+ext[:-1])
    y=resample_poly(b.reshape(-1)[:int(dur*sr2)],1,OS); y=sosfilt(butter(2,5500/(SR/2),output='sos'),y); return y/np.max(np.abs(y)+1e-9)
LEAD=0.7; END=(t1-t0)+2.6
VEND=END                                    # where the picture stops
if not a.no_endcard and notes:               # the outro starts right as the last note is played; its ring carries on underneath
    VEND=min(END,max(n['t'] for n in notes)-t0+0.12); END=VEND+2.0
mix=np.zeros(int((END+LEAD)*SR))
if a.sound=='guitar':
    import sf2guitar
    sf2guitar.load(a.soundfont or sf2guitar.PATH)
for n in notes:
    if a.sound=='guitar': p=sf2guitar.note(n['pitch']+cents/100,n.get('len',3.0)+0.1,SR,program=a.program)*n.get('vel',rng.uniform(0.75,1.0))
    else: p=pluck(n['pitch'])*rng.uniform(0.75,1.0)
    if n.get('len'): L=int(n['len']*SR); F=int(0.06*SR); p=p[:L+F]*np.r_[np.ones(min(L,len(p))),np.linspace(1,0,F)][:len(p[:L+F])]      # damped when the note ends
    i=int((n['t']-t0+LEAD)*SR); e=min(len(mix),i+len(p)); mix[i:e]+=p[:e-i]
mix=mix/np.max(np.abs(mix))*0.6
if VEND<(t1-t0)+2.6: mix[-int(0.8*SR):]*=np.linspace(1,0,int(0.8*SR))   # let the last note ring out
if a.stem:
    import librosa
    real,_=librosa.load(a.stem,sr=SR,mono=True,offset=t0,duration=END); real=np.concatenate([np.zeros(int(LEAD*SR)),real]); real=np.pad(real,(0,len(mix)))[:len(mix)]; real=real/np.max(np.abs(real))*0.6
    if VEND<(t1-t0)+2.6: real[-int(0.8*SR):]*=np.linspace(1,0,int(0.8*SR))
    audio=np.stack([real,mix],1)
else: audio=mix
import endcard as ec
SH=a.format=='shorts'; W,H,FPS=(1080,1920,30) if SH else (1280,720,30); ec.configure(W,H,a.brand,a.site)
if not a.no_endcard: audio=np.pad(audio,[(0,int(ec.duration()*SR))]+[(0,0)]*(audio.ndim-1))      # silence under the outro
wav=a.out+'.tmp.wav'; sf.write(wav,audio,SR)
# ---------- video ----------
# layout: landscape 1280x720, or vertical 1080x1920 for Shorts (bigger type; nothing important in the top ~150 px or bottom ~300 px, where the app's own buttons sit)
if SH: ROWT,ROWS,X0,X1,SP,OY,ROW0,PITCH,SC=3.4,6,84,1020,28,170,340,215,1.3
else:  ROWT,ROWS,X0,X1,SP,OY,ROW0,PITCH,SC=4.6,3,80,1240,24,18,95,205,1.0
PXS=(X1-X0)/ROWT; PAGE=ROWS*ROWT
F=lambda s,b=False:ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans%s.ttf'%('-Bold' if b else ''),s)
fT,fN,fS,fB,fH=F(int(22*SC),True),F(int(21*SC),True),F(int(14*SC)),F(int(16*SC),True),F(int(30*SC),True)
BG=(17,24,39);GRID=(75,85,99);TXT=(229,231,235);MUT=(156,163,175); COL={'ok':(52,211,153),'unc':(251,191,36),'bad':(248,113,113)}
rowy=[ROW0+r*PITCH for r in range(ROWS)]
MARKS=json.load(open(a.marks)) if a.marks else []
title=a.title or f'strings {" ".join(reversed(NAMES_S))} · {key["name"]}'+(f' · capo {a.capo}' if a.capo else '')
def frame(t):
    im=Image.new('RGB',(W,H),BG); d=ImageDraw.Draw(im); page=int(max(t,0)//PAGE)
    if SH: d.text((40,OY),title,font=fT,fill=TXT)
    else: d.text((40,18),'Transcription – '+title,font=fT,fill=TXT); d.text((40,50),'fret numbers count from the '+('capo' if a.capo else 'nut')+' (0 = open string) · note names are the sounding pitches · section starts at %.1f s'%t0,font=fS,fill=MUT)
    d.text((W-40,OY+(52 if SH else 0)),f'{max(t,0)+t0:6.2f} s',font=fH,fill=TXT,anchor='ra')
    for m in MARKS:
        if m['t0']-t0<=t<m['t1']-t0: d.text((40,OY+(80 if SH else 80)),m['label'],font=fT,fill=tuple(m.get('color',[96,165,250])))
    cur=None
    for e in ev:
        if e['t']<=t and e['pf']: cur=e
    if cur and t-cur['t']<0.6: d.text(((40,OY+56) if SH else (W-40,50)),f"{cur['name']}  ·  {NAMES_S[cur['pf'][0]]} string, fret {cur['pf'][1]}",font=fB,fill=COL[cur['k']],anchor='la' if SH else 'ra')
    for r in range(ROWS):
        y0=rowy[r]; base=page*PAGE+r*ROWT
        for m in MARKS:
            u0=max(m['t0']-t0,base); u1=min(m['t1']-t0,base+ROWT)
            if u1>u0:
                c=m.get('color',[96,165,250]); bc=tuple(int(v*0.30+BG[i]*0.70) for i,v in enumerate(c))
                xa=X0+(u0-base)*PXS; xb=X0+(u1-base)*PXS; d.rectangle([xa,y0-44,xb,y0+(ns-1)*SP+34],fill=bc)
                d.line([(xa,y0-44),(xb,y0-44)],fill=tuple(c),width=5)
        for s in range(ns):
            y=y0+s*SP; d.line([(X0-10,y),(X1+10,y)],fill=GRID,width=1); d.text((X0-30,y),NAMES_S[ns-1-s],font=fS,fill=MUT,anchor='mm')
        for q in range(int(ROWT)+1): d.text((X0+q*PXS,y0-18),f'{base+q+t0:.1f}',font=fS,fill=(107,114,128),anchor='mm')
        if base<=t<base+ROWT: x=X0+(t-base)*PXS; d.line([(x,y0-8),(x,y0+(ns-1)*SP+8)],fill=(96,165,250),width=2)
    lastx={}
    for e in ev:
        if not (page*PAGE<=e['t']<(page+1)*PAGE): continue
        r=int((e['t']-page*PAGE)//ROWT); x=X0+(e['t']-page*PAGE-r*ROWT)*PXS; age=t-e['t']; c=COL[e['k']]
        dim=tuple(int(v*0.55+BG[i]*0.45) for i,v in enumerate(c)); col=(209,213,219) if age<0 else (c if age<0.25 else dim)
        if e['pf'] is None:
            d.text((x,rowy[r]+(ns-1)*SP/2),'x',font=fN,fill=(107,114,128),anchor='mm'); lab_y=rowy[r]+(ns-1)*SP+24
        else:
            s,f=e['pf']; y=rowy[r]+disp(s)*SP; lab=str(f); tw=d.textlength(lab,font=fN)
            if 0<=age<0.45:
                al=1-age/0.45; rr=13+10*(age/0.45); d.ellipse([x-rr,y-rr,x+rr,y+rr],outline=tuple(int(v*al+BG[i]*(1-al)) for i,v in enumerate(c)),width=3)
            d.rectangle([x-tw/2-3,y-12,x+tw/2+3,y+12],fill=BG); d.text((x,y),lab,font=fN,fill=col,anchor='mm'); lab_y=rowy[r]+(ns-1)*SP+24
        lvl=(lastx.get(r,(-99,1))[1]+1)%2 if x-lastx.get(r,(-99,0))[0]<30 else 0; lastx[r]=(x,lvl)
        d.text((x,lab_y+lvl*int(17*SC)),e['name']+('?' if e['k']=='unc' else '')+('!' if e['k']=='bad' else ''),font=fS,fill=(MUT if age<0 else (c if age<0.25 else dim)),anchor='mm')
    return im
# ---------- repeat layout: a section that repeats back to back is drawn once (xN) and the playhead loops through it ----------
LAY=json.load(open(a.layout)) if a.layout else None
if LAY:
    assert SH, '--layout needs --format shorts'
    RL=LAY['rowlen']; RPP=LAY.get('rows_per_page',5); P2=LAY.get('pitch',258); PXS2=(X1-X0)/RL; SEGS=[]; ROWL=[]
    for sg in LAY['segments']:
        reps=sg.get('reps',1); U=(sg['t1']-sg['t0'])/reps; nr=max(1,int(np.ceil(U/RL-0.02)))
        S=dict(t0=sg['t0'],t1=sg['t1'],reps=reps,U=U,label=sg.get('label',''),color=tuple(sg['color']) if sg.get('color') else None,row0=len(ROWL),nr=nr)
        for k in range(nr): ROWL.append(dict(seg=len(SEGS),a=sg['t0']+k*RL))
        SEGS.append(S)
    for e in ev:
        es=e['t']+t0; e['row']=None
        for si,S in enumerate(SEGS):
            if S['t0']<=es<S['t1']:
                if es<S['t0']+S['U']: k=min(int((es-S['t0'])//RL),S['nr']-1); e['row']=S['row0']+k; e['seg']=si; e['x']=(es-ROWL[e['row']]['a'])*PXS2; e['es']=es
                break
    def frame2(t):
        im=Image.new('RGB',(W,H),BG); d=ImageDraw.Draw(im); T=t+t0
        d.text((40,OY),title,font=fT,fill=TXT); d.text((W-40,OY+52),f'{max(t,0)+t0:6.2f} s',font=fH,fill=TXT,anchor='ra')
        si=0
        for i,S in enumerate(SEGS):
            if T>=S['t0']: si=i
        S=SEGS[si]; rr=int(min(max((T-S['t0'])//S['U'],0),S['reps']-1)) if T>=S['t0'] else 0
        local=min(max(T-S['t0']-rr*S['U'],0),S['U']-1e-6); kk=min(int(local//RL),S['nr']-1); act=S['row0']+kk; page=act//RPP
        if S['label']:
            d.text((40,OY+112),S['label']+(f"  ·  repeat {rr+1} of {S['reps']}" if S['reps']>1 else ''),font=fT,fill=S['color'] or TXT)
        cur=None
        for e in ev:
            if e['t']<=t and e['pf']: cur=e
        if cur and t-cur['t']<0.6: d.text((40,OY+56),f"{cur['name']}  ·  {NAMES_S[cur['pf'][0]]} string, fret {cur['pf'][1]}",font=fB,fill=COL[cur['k']],anchor='la')
        for ri in range(page*RPP,min(len(ROWL),(page+1)*RPP)):
            R=ROWL[ri]; G=SEGS[R['seg']]; y0=ROW0+40+(ri%RPP)*P2
            if G['color']:
                bc=tuple(int(v*0.30+BG[i]*0.70) for i,v in enumerate(G['color'])); d.rectangle([X0-6,y0-44,X1+6,y0+(ns-1)*SP+34],fill=bc); d.line([(X0-6,y0-44),(X1+6,y0-44)],fill=G['color'],width=5)
            if G['reps']>1:
                d.rectangle([X1-84,y0-74,X1+6,y0-44],fill=G['color'] or TXT); d.text((X1-39,y0-59),f"x{G['reps']}",font=fB,fill=BG,anchor='mm')
            for s_ in range(ns):
                y=y0+s_*SP; d.line([(X0-10,y),(X1+10,y)],fill=GRID,width=1); d.text((X0-30,y),NAMES_S[ns-1-s_],font=fS,fill=MUT,anchor='mm')
            for q in range(int(RL)+1): d.text((X0+q*PXS2,y0-18),f"{R['a']+q:.1f}",font=fS,fill=(107,114,128),anchor='mm')
            if ri==act: x=X0+(local-kk*RL)*PXS2; d.line([(x,y0-8),(x,y0+(ns-1)*SP+8)],fill=(96,165,250),width=2)
        lastx={}
        for e in ev:
            if e['row'] is None or e['row']//RPP!=page: continue
            G=SEGS[e['seg']]; y0=ROW0+40+(e['row']%RPP)*P2; x=X0+e['x']
            if G['reps']>1:
                r2=(int(min(max((T-G['t0'])//G['U'],0),G['reps']-1)) if T>=G['t0'] else 0) if T<G['t1'] else G['reps']-1
            else: r2=0
            age=T-(e['es']+r2*G['U']); c=COL[e['k']]
            dim=tuple(int(v*0.55+BG[i]*0.45) for i,v in enumerate(c)); col=(209,213,219) if age<0 else (c if age<0.25 else dim)
            if e['pf'] is None:
                d.text((x,y0+(ns-1)*SP/2),'x',font=fN,fill=(107,114,128),anchor='mm')
            else:
                s_,f=e['pf']; y=y0+disp(s_)*SP; lab=str(f); tw=d.textlength(lab,font=fN)
                if 0<=age<0.45:
                    al=1-age/0.45; rr_=13+10*(age/0.45); d.ellipse([x-rr_,y-rr_,x+rr_,y+rr_],outline=tuple(int(v*al+BG[i]*(1-al)) for i,v in enumerate(c)),width=3)
                d.rectangle([x-tw/2-3,y-12,x+tw/2+3,y+12],fill=BG); d.text((x,y),lab,font=fN,fill=col,anchor='mm')
            lab_y=y0+(ns-1)*SP+24; key=e['row']
            lvl=(lastx.get(key,(-99,1))[1]+1)%2 if x-lastx.get(key,(-99,0))[0]<30 else 0; lastx[key]=(x,lvl)
            d.text((x,lab_y+lvl*int(17*SC)),e['name']+('?' if e['k']=='unc' else '')+('!' if e['k']=='bad' else ''),font=fS,fill=(MUT if age<0 else (c if age<0.25 else dim)),anchor='mm')
        return im
FR=frame2 if LAY else frame
p=subprocess.Popen(['ffmpeg','-y','-loglevel','error','-f','rawvideo','-pix_fmt','rgb24','-s',f'{W}x{H}','-r',str(FPS),'-i','-','-i',wav,'-c:v','libx264','-pix_fmt','yuv420p','-crf','20','-c:a','aac','-b:a','160k','-shortest',a.out],stdin=subprocess.PIPE)
for i in range(int((VEND+LEAD)*FPS)): p.stdin.write(FR(i/FPS-LEAD).tobytes())
if not a.no_endcard:
    last=FR(VEND)
    for i in range(int(ec.duration()*FPS)): p.stdin.write(ec.frame(i/FPS,last).tobytes())
p.stdin.close(); p.wait(); os.remove(wav); print('wrote',a.out,f'({len(notes)} notes, key {key["name"]}, tuning {cents:+.0f} cents)')
