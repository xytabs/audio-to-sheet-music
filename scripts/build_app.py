#!/usr/bin/env python3
"""Make the corrector web app.  usage: build_app.py APPDIR AUDIO_MP3 MONO_WAV   (APPDIR must already hold notes.json from transcribe.py)
Writes spec.png (pitch-row spectrogram, 12 px per semitone, 100 px/s), copies the audio as stem.mp3, installs index.html + serve.py. Then: cd APPDIR && python3 serve.py [port]  (default 8767)."""
import sys, os, json, shutil, numpy as np
appdir,audio,wav=sys.argv[1:4]; here=os.path.dirname(os.path.abspath(__file__))
d=json.load(open(os.path.join(appdir,'notes.json'))); LO,HI=d['lo'],d['hi']
os.environ['PT_TUN']=str(d['tuning_cents']/100); sys.path.insert(0,here)
import librosa, matplotlib; matplotlib.use('Agg'); import matplotlib.pyplot as plt; from scipy.ndimage import zoom
SR=22050; PXS=100; ROWPX=12; y,_=librosa.load(wav,sr=SR); S=np.abs(librosa.stft(y,n_fft=4096,hop_length=220)); fr=np.fft.rfftfreq(4096,1/SR); rows=[]
for m in range(HI,LO-1,-1):
    f0=440*2**((m-69+d['tuning_cents']/100)/12); sel=(fr>=f0*2**(-0.5/12))&(fr<=f0*2**(0.5/12))
    if not sel.any(): sel=np.abs(fr-f0)==np.abs(fr-f0).min()
    rows.append(S[sel].max(0))
M=20*np.log10(np.array(rows)+1e-6); M=((np.clip(M-M.max(),-60,0)+60)/60)**1.3
img=zoom(np.repeat(M,ROWPX,axis=0),(1,int(round(len(y)/SR*PXS))/M.shape[1]),order=1)
plt.imsave(os.path.join(appdir,'spec.png'),img,cmap='magma',vmin=0,vmax=1)
shutil.copy(audio,os.path.join(appdir,'stem.mp3'))
for f in ('index.html','serve.py'): shutil.copy(os.path.join(here,'..','app',f),os.path.join(appdir,f))
json.dump({'scripts':here,'python':sys.executable},open(os.path.join(appdir,'demo_cfg.json'),'w'))   # lets the page's 'Export demo video' button find make_demo.py
os.makedirs(os.path.join(appdir,'backups'),exist_ok=True); print('app ready in',appdir)
