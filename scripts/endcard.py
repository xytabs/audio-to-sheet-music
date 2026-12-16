"""Animated outro for the demo video. A slanted accent-colour wipe replaces the last video frame with a card:
the brand name (xy white + tabs green, like xytabs.com) pops in first, moves up and shrinks a little, then "Created with the audio-to-sheet-music Claude skill" appears under it, then the install command types out and the website appears.
Use: endcard.configure(W,H); img=endcard.frame(t_seconds, last_video_frame_as_PIL_RGB); endcard.duration() = length in seconds. Text only - no logos."""
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter
W,H=1280,720; BG=(20,20,20); TXT=(255,255,255); MUT=(179,179,179); GREEN=(29,185,84); ACC=GREEN; ORANGE=(217,119,87); BOX=(30,30,30); EDGE=(64,64,64)   # colours of xytabs.com
BRAND,SITE='xytabs','xytabs.com'
F=lambda s,b=False:ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans%s.ttf'%('-Bold' if b else ''),s)
M=lambda s:ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf',s)
cl=lambda x:max(0.0,min(1.0,x))
def in_out(x): x=cl(x); return 4*x**3 if x<.5 else 1-(-2*x+2)**3/2               # easeInOutCubic
def back(x,s=1.9): x=cl(x); return 1+(s+1)*(x-1)**3+s*(x-1)**2                       # easeOutBack: overshoots then settles
def out(x): x=cl(x); return 1-(1-x)**3
TRANS=0.9; MV0,MVD=1.35,0.65; TT=1.95; CMD='npx skills add xytabs/audio-to-sheet-music'; TYPE_AT,CPS=TT+1.65,26.0
def card_bg():
    yy,xx=np.mgrid[0:H,0:W]; r=np.hypot((xx-W/2)/(W*.55),(yy-H*.42)/(H*.6)); g=np.clip(1-r,0,1)**2*0.16
    a=np.array(BG,float)[None,None,:]*(1-g[...,None])+np.array(ACC,float)[None,None,:]*g[...,None]; return a.astype(np.float32)
BGA=card_bg()
def configure(w,h,brand=None,site=None):
    global W,H,BGA,BRAND,SITE; W,H=w,h; BGA=card_bg()
    if brand is not None: BRAND=brand
    if site is not None: SITE=site
    build()
def duration(): return TYPE_AT+len(CMD)/CPS+(3.0 if SITE else 2.6)   # seconds the outro lasts, from the start of the wipe
def sprite(draw_fn,size):
    im=Image.new('RGBA',size,(0,0,0,0)); draw_fn(ImageDraw.Draw(im)); return im
def place(base,sp,cx,cy,t,t0,dur=0.5,rise=26,spin=0,mul=1.0):
    """Pop-in: scale springs 0.55 -> overshoot -> 1, fades in over the first half, rises into place."""
    p=(t-t0)/dur
    if p<=0: return
    sc=(0.55+0.45*back(p))*mul; al=out(p*2); w,h=sp.size; s2=sp.resize((max(1,int(w*sc)),max(1,int(h*sc))),Image.LANCZOS)
    if spin: s2=s2.rotate(spin*(1-out(p)),Image.BICUBIC,expand=True)
    if al<1: s2.putalpha(s2.getchannel('A').point(lambda v:int(v*al)))
    base.alpha_composite(s2,(int(cx-s2.width/2),int(cy+(1-out(p))*rise-s2.height/2)))
def text_sprite(txt,font,fill):
    b=ImageDraw.Draw(Image.new('RGBA',(1,1))).textbbox((0,0),txt,font=font); w,h=b[2]+16,b[3]+16
    return sprite(lambda d:d.text((8,8),txt,font=font,fill=fill),(w,h))
def build():
    global S_PARTS,S_SITE,S_CREATED
    TF=F(96,True); parts=[('xy',TXT),('tabs',GREEN)] if BRAND=='xytabs' else [(BRAND,TXT)]   # the xytabs.com logo is 'xy' white + 'tabs' green
    S_PARTS=[text_sprite(w,TF,c) for w,c in parts]
    S_SITE=text_sprite(SITE,F(40,True),GREEN) if SITE else None
    segs=[('Created with the ',F(36),MUT),('audio-to-sheet-music',M(38),GREEN),(' Claude skill',F(36),MUT)]     # one line: the skill name is green mono, the rest the same grey sans
    dd=ImageDraw.Draw(Image.new('RGBA',(1,1))); ws=[dd.textlength(t,font=f) for t,f,_ in segs]; tot=int(sum(ws))+16
    im=Image.new('RGBA',(tot,64),(0,0,0,0)); d=ImageDraw.Draw(im); x=8
    for (t,f,c),w in zip(segs,ws): d.text((x,32),t,font=f,fill=c,anchor='lm'); x+=w
    k=min(1.0,0.9*W/tot); S_CREATED=im.resize((int(tot*k),int(64*k)),Image.LANCZOS) if k<1 else im
S_GET=text_sprite('Get it:',F(22),MUT)
CF=M(30); BW=int(ImageDraw.Draw(Image.new('RGB',(1,1))).textlength(CMD,font=CF))+88; BH=70
def box_sprite(n,cursor,glow):
    pad=30; im=Image.new('RGBA',(BW+2*pad,BH+2*pad),(0,0,0,0)); d=ImageDraw.Draw(im)
    if glow>0:
        g=Image.new('RGBA',im.size,(0,0,0,0)); ImageDraw.Draw(g).rounded_rectangle([pad,pad,pad+BW,pad+BH],radius=13,outline=ACC+(int(200*glow),),width=4); im.alpha_composite(g.filter(ImageFilter.GaussianBlur(8)))
    d.rounded_rectangle([pad,pad,pad+BW,pad+BH],radius=13,fill=BOX,outline=ACC if glow>0 else EDGE,width=2)
    d.text((pad+28,pad+BH/2),'$',font=CF,fill=MUT,anchor='lm'); x=pad+58; txt=CMD[:n]; d.text((x,pad+BH/2),txt,font=CF,fill=ACC,anchor='lm')
    if cursor: cx=x+d.textlength(txt,font=CF)+3; d.rectangle([cx,pad+BH/2-17,cx+3,pad+BH/2+17],fill=TXT)
    return im
def card(t):
    im=Image.fromarray(BGA.astype(np.uint8)).convert('RGBA')
    mv=in_out((t-MV0)/MVD)                                  # 0 -> 1: the brand moves up and shrinks a little
    ws=[s.width-16 for s in S_PARTS]; sc=1-0.2*mv; x=W/2-sum(ws)*sc/2; by=int(H*0.4417)+(int(H*0.30)-int(H*0.4417))*mv
    for i,s in enumerate(S_PARTS):
        w=ws[i]*sc; place(im,s,x+w/2,by,t,TRANS-0.1+0.16*i,dur=0.55,rise=34,mul=sc); x+=w
    place(im,S_CREATED,W/2,int(H*0.43),t,MV0+MVD-0.05,dur=0.6,rise=30)
    place(im,S_GET,W/2,int(H*0.58),t,TT+0.95)
    bt=TT+1.15
    if t>bt:
        n=int(max(0,t-TYPE_AT)*CPS); n=min(n,len(CMD)); typing=0<n<len(CMD) or t<TYPE_AT+len(CMD)/CPS
        done=TYPE_AT+len(CMD)/CPS; cursor=typing or (int((t-done)*2.2)%2==0)
        glow=cl(1-abs(t-done-0.25)/0.5) if t>done else 0                                 # one soft pulse when the command is complete
        place(im,box_sprite(n,cursor,glow),W/2,int(H*0.675),t,bt,dur=0.55,rise=40)
        if S_SITE: place(im,S_SITE,W/2,int(H*0.80),t,TYPE_AT+len(CMD)/CPS+0.1,dur=0.6,rise=30)      # website pops in once the command is typed
    return im
def frame(t,last):
    """t seconds since the end of the video; `last` = PIL RGB of the final video frame."""
    c=card(t)
    if t>=TRANS: return c.convert('RGB')
    p=in_out(t/TRANS); sc=1-0.06*p; o=last.resize((int(W*sc),int(H*sc)),Image.LANCZOS)
    old=Image.new('RGB',(W,H),BG); old.paste(o,((W-o.width)//2-int(40*p),(H-o.height)//2))
    old=Image.blend(old,Image.new('RGB',(W,H),BG),0.55*p)
    yy,xx=np.mgrid[0:H,0:W]; BAND=300; slope=0.36; edge=-BAND-200-slope*H/2+p*(W+BAND+400+slope*H)+slope*(yy-H/2)
    a=np.asarray(old,np.float32); b=np.asarray(c.convert('RGB'),np.float32); acc=np.array(ACC,np.float32)
    out_=np.where((xx>edge)[...,None],a,b)                                           # right of the band: old frame; left: card
    q=np.clip(1-(edge-xx)/BAND,0,1); inb=((xx<=edge)&(xx>edge-BAND))                # inside the band: accent that fades out behind its leading edge
    k=(inb*(q**1.6))[...,None]; out_=out_*(1-k*0.92)+acc*(k*0.92)
    return Image.fromarray(np.clip(out_,0,255).astype(np.uint8))
build()
