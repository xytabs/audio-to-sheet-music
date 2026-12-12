"""Estimate the recording's tuning offset (cents vs A440) from a weighted histogram of spectral peaks. librosa.estimate_tuning overestimated here (+27 vs +12 cents)."""
import numpy as np, librosa, sys
def estimate_cents(y,sr):
    S=np.abs(librosa.stft(y,n_fft=16384,hop_length=4096)); fr=librosa.fft_frequencies(sr=sr,n_fft=16384); band=(fr>150)&(fr<2000); cs=[];ws=[]
    for k in range(S.shape[1]):
        m=S[:,k]; pk=np.where((m[1:-1]>m[:-2])&(m[1:-1]>m[2:])&band[1:-1])[0]+1
        if not len(pk): continue
        for p in pk:
            if m[p]<m[pk].max()*0.15: continue
            a,b,c=np.log(m[p-1]+1e-9),np.log(m[p]+1e-9),np.log(m[p+1]+1e-9); d=0.5*(a-c)/(a-2*b+c)
            midi=69+12*np.log2((p+d)*sr/16384/440); cs.append(((midi+0.5)%1-0.5)*100); ws.append(m[p])
    c=np.array(cs); w=np.array(ws); h,e=np.histogram(c,bins=np.arange(-50,51,5),weights=w); pk=e[np.argmax(h)]+2.5
    sel=np.abs(((c-pk+50)%100)-50)<12
    return float(np.average(((c[sel]-pk+50)%100)-50+pk,weights=w[sel]))
if __name__=='__main__':
    y,sr=librosa.load(sys.argv[1],sr=22050,mono=True); print(round(estimate_cents(y,sr),1),'cents')
