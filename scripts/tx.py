import numpy as np, librosa
from scipy.optimize import nnls
from scipy.signal import find_peaks
import ptcfg
SR=ptcfg.SR; NFFT=4096; HOP=256; TUN=ptcfg.TUN
MIDI=np.arange(ptcfg.LO,ptcfg.HI+1)
FREQS=np.fft.rfftfreq(NFFT,1/SR)
def stft_mag(y): return np.abs(librosa.stft(y,n_fft=NFFT,hop_length=HOP,window='hann',center=True))
def templates(nh=10,decay=0.8,sig=1.0,fmin=120,fmax=5000):
    A=np.zeros((len(FREQS),len(MIDI))); df=SR/NFFT
    for j,m in enumerate(MIDI):
        f0=440*2**((m-69+TUN)/12)
        for h in range(1,nh+1):
            f=h*f0*np.sqrt(1+1e-4*h*h)
            if f>fmax: break
            A[:,j]+=h**-decay*np.exp(-0.5*((FREQS-f)/(sig*df))**2)
    A[~((FREQS>=fmin)&(FREQS<=fmax)),:]=0
    return A/np.linalg.norm(A,axis=0,keepdims=True)
def frame_at(S,t):
    k=int(round(t*SR/HOP)); return S[:,min(max(k,0),S.shape[1]-1)]
def onsets(y,delta=0.06):
    """Log-magnitude spectral flux peaks. Validated: 100% recall on clean synth; times come out ~8 ms early (add 0.008)."""
    S=np.abs(librosa.stft(y,n_fft=1024,hop_length=HOP)); L=np.log1p(30*S)
    flux=np.concatenate([[0],np.maximum(0,np.diff(L,axis=1)).sum(0)]); flux/=np.max(flux)
    pk,_=find_peaks(flux,height=delta,distance=int(0.06*SR/HOP),prominence=delta*0.7)
    return pk*HOP/SR+0.008, flux
def attack(S,t,alpha=0.6,lead=0.06,pre=0.10):
    """Positive-flux 'new energy' spectrum at an onset: frame just after minus alpha * frame just before."""
    return np.maximum(0,frame_at(S,t+lead)-alpha*frame_at(S,t-pre))
