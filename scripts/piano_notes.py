#!/usr/bin/env python3
"""Piano notes with the ByteDance piano model (piano_transcription_inference), ONLY if the model file is already on this machine.
usage: piano_notes.py AUDIO OUT_PREFIX [--ckpt MODEL_FILE] [--from T0] [--to T1] [--onset 0.3] [--check-sha256 HEX]
Writes OUT_PREFIX.mid and OUT_PREFIX.json ([{t, end, pitch, vel}]).
This script NEVER downloads anything. The library would run `wget` for a missing checkpoint without a checksum; here a missing
file stops the script first (exit 3) with instructions. The checkpoint is a pickled torch file: use only a copy you fetched
yourself from a source you trust, and compare its SHA-256 (sha256sum FILE) with the value you expect (--check-sha256 does that).
Ask the user whether the model is installed and where, and pass that path as --ckpt. Fallback location: ~/piano_transcription_inference_data/note_F1=0.9677_pedal_F1=0.9186.pth (or PT_PIANO_CKPT)."""
import sys, os, json, hashlib, argparse
CK = os.environ.get('PT_PIANO_CKPT') or os.path.expanduser('~/piano_transcription_inference_data/note_F1=0.9677_pedal_F1=0.9186.pth')
ap = argparse.ArgumentParser(); ap.add_argument('audio'); ap.add_argument('out'); ap.add_argument('--from', dest='t0', type=float, default=0.0); ap.add_argument('--to', dest='t1', type=float)
ap.add_argument('--onset', type=float, default=0.3, help='onset threshold; the model default is 0.3, lower finds more (and weaker) notes'); ap.add_argument('--check-sha256'); ap.add_argument('--ckpt', help='path to the model file, as the user told you (overrides the default location and PT_PIANO_CKPT)'); a = ap.parse_args()
if a.ckpt: CK = os.path.expanduser(a.ckpt)
if not os.path.isfile(CK) or os.path.getsize(CK) < 100_000_000:
    print('piano model not found at %s (or incomplete).\nNot downloading it. It is optional: without it, use basic-pitch on the no-vocals mix (see SKILL.md). '
          'If you want the model, fetch the file yourself from a source you trust, check its SHA-256, and put it at that path (or set PT_PIANO_CKPT).' % CK, file=sys.stderr)
    sys.exit(3)
if a.check_sha256:
    h = hashlib.sha256(open(CK, 'rb').read()).hexdigest()
    if h != a.check_sha256.lower(): sys.exit('SHA-256 mismatch: %s != expected %s. Not loading it (it is a pickled file).' % (h, a.check_sha256))
try:
    import librosa, numpy as np
    from piano_transcription_inference import PianoTranscription, sample_rate
except ImportError as e:
    sys.exit('missing package (%s). Install piano_transcription_inference, torch and torchlibrosa yourself (pin the versions you checked).' % e)
d = None if a.t1 is None else a.t1 - a.t0
y, _ = librosa.load(a.audio, sr=sample_rate, mono=True, offset=a.t0, duration=d)
pt = PianoTranscription(device='cpu', checkpoint_path=CK); pt.onset_threshold = a.onset
pt.transcribe(y, a.out + '.mid')
import pretty_midi
m = pretty_midi.PrettyMIDI(a.out + '.mid')
ns = sorted([dict(t=round(n.start + a.t0, 3), end=round(n.end + a.t0, 3), pitch=n.pitch, vel=n.velocity) for i in m.instruments for n in i.notes], key=lambda n: n['t'])
json.dump(ns, open(a.out + '.json', 'w')); print(len(ns), 'notes ->', a.out + '.json')
