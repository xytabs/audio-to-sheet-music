#!/usr/bin/env python3
"""Detect a repeating loop (same harmony every N bars), choose the best ORIGINAL instance and copy it over all instances.
usage: repeat_original.py NOTES.json BPM BAR1 --bars 2 --loops 4 --end 26.5 [--offset -0.015] [--original K] [--out forced.json] [--layout layout.json] [--audio mix.wav]
Instances are consecutive N-bar windows starting at the bar line BAR1 (or --lead-slots sixteenths before it, when a pickup belongs to the loop) (window starts 0.08 s early so notes played slightly early stay inside).
Prints (1) the HARMONY similarity between the instances (chroma cosine: from the audio if --audio is given, else from the notes) and
(2) the NOTE similarity (Dice on sixteenth-slot+pitch sets) and how well each instance explains the others. The best original = the instance with the
highest mean Dice (--original K forces instance K, counted from 1). --out writes a copy where every full instance, and the cut last one, holds the
original's notes; --layout writes a make_demo.py --layout file (the repeats are drawn once, with an xN badge). Notes outside the instances stay as they are.
Ask the user before using --out for the final file: it overwrites the differences between instances. Needs numpy (+ librosa for --audio)."""
import json, argparse, numpy as np
ap = argparse.ArgumentParser(); ap.add_argument('notes'); ap.add_argument('bpm', type=float); ap.add_argument('bar1', type=float)
ap.add_argument('--bars', type=int, default=2); ap.add_argument('--loops', type=int, default=4); ap.add_argument('--end', type=float)
ap.add_argument('--offset', type=float, default=0.0); ap.add_argument('--lead-slots', type=int, default=0, help='start each instance this many sixteenths BEFORE the bar line (a pickup that belongs to the loop)'); ap.add_argument('--original', type=int); ap.add_argument('--out'); ap.add_argument('--layout'); ap.add_argument('--audio')
a = ap.parse_args()
d = json.load(open(a.notes)); N = sorted(d['notes'], key=lambda n: n['t']); B = 60 / a.bpm; L = a.bars * 4 * B; S = B / 4; CUT = 0.08
start = lambda k: a.bar1 - a.lead_slots * (B / 4) - CUT + k * L
def win(k): return [n for n in N if start(k) <= n['t'] < start(k) + L]
n = a.loops
# harmony
if a.audio:
    import librosa
    y, sr = librosa.load(a.audio, sr=22050, mono=True); C = librosa.feature.chroma_cqt(y=y, sr=sr, hop_length=512, fmin=librosa.note_to_hz('C2'), n_octaves=5); tt = librosa.frames_to_time(np.arange(C.shape[1]), sr=sr, hop_length=512)
    H = []
    for k in range(n):
        v = []
        for b in range(a.bars * 4):
            s = (tt >= start(k) + b * B) & (tt < start(k) + (b + 1) * B); c = C[:, s].mean(1); v.append(c / (np.linalg.norm(c) + 1e-9))
        H.append(np.concatenate(v))
    src = 'audio chroma, per beat'
else:
    H = []
    for k in range(n):
        v = np.zeros((a.bars * 4, 12))
        for x in win(k): v[min(int((x['t'] - start(k)) / B), a.bars * 4 - 1), x['pitch'] % 12] += 1
        H.append(v.ravel())
    src = 'notes, per beat'
cos = lambda x, y: float(x @ y / (np.linalg.norm(x) * np.linalg.norm(y) + 1e-9))
print('HARMONY similarity between the %d-bar instances (%s):' % (a.bars, src))
for i in range(n): print('  instance %d  ' % (i + 1) + '  '.join('%.2f' % cos(H[i], H[j]) for j in range(n)))
def slots(k): return {(round((x['t'] - a.bar1 + a.lead_slots * S - a.offset - k * L) / S), x['pitch']) for x in win(k)}
A = [slots(k) for k in range(n)]; dice = lambda p, q: 2 * len(p & q) / (len(p) + len(q)) if p or q else 1.0
print('notes per instance:', [len(win(k)) for k in range(n)])
print('NOTE similarity (Dice):')
for i in range(n): print('  instance %d  ' % (i + 1) + '  '.join('%.2f' % dice(A[i], A[j]) for j in range(n)))
score = [float(np.mean([dice(A[i], A[j]) for j in range(n) if j != i])) for i in range(n)]
print('how well each instance explains the others (mean Dice):', '  '.join('%d: %.2f' % (i + 1, s) for i, s in enumerate(score)))
best = (a.original - 1) if a.original else int(np.argmax(score)); print('original = instance %d%s' % (best + 1, ' (chosen by the user)' if a.original else ' (best mean Dice)'))
if a.out:
    tpl = [dict(x, t=round(x['t'] - start(best), 4)) for x in win(best)]; end = a.end or 1e9
    keep = [x for x in N if not (start(0) <= x['t'] < start(n) + L)]; add = []; ch = []
    for k in range(n + 1):
        before = len(win(k)); got = 0
        for x in tpl:
            t = round(start(k) + x['t'], 4)
            if t <= end: add.append(dict(x, t=t)); got += 1
        ch.append((k + 1, before, got))
    out = sorted(keep + add, key=lambda x: x['t'])
    for i, x in enumerate(out): out[i]['id'] = i
    d['notes'] = out; json.dump(d, open(a.out, 'w'))
    print('wrote', a.out, '; per instance notes before -> after:', ', '.join('%d: %d -> %d' % c for c in ch), '(the last one is cut at --end)')
if a.layout:
    U = round(L, 4); segs = []
    if start(0) > 0.05: segs.append(dict(t0=0.0, t1=round(start(0), 4), reps=1))
    segs.append(dict(t0=round(start(0), 4), t1=round(start(n), 4), reps=n, label='THE LOOP (original = instance %d)' % (best + 1), color=[251, 191, 36]))
    if a.end and a.end > start(n) + 0.05: segs.append(dict(t0=round(start(n), 4), t1=round(a.end, 4), reps=1, label='the loop again (cut at the end)', color=[251, 191, 36]))
    json.dump(dict(rowlen=U, rows_per_page=5, pitch=258, segments=segs), open(a.layout, 'w'), indent=1); print('wrote', a.layout)
