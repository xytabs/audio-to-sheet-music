#!/usr/bin/env python3
"""Find the standard interval ("the beat grid") between the notes, and optionally build a RIGID version snapped to it.
usage: estimate_beat.py NOTES.json BPM BAR1_SECONDS [--from T0] [--snap OUT.json] [--div 4]
Prints, for quarter / eighth / eighth-triplet / sixteenth grids, the best grid offset and how many note events (notes within 60 ms
= one event) lie within 30 ms of the grid. --snap writes a copy where every event is moved onto the best grid of --div steps per beat
(4 = sixteenths; default = the grid with the smallest step that still explains >= 75% of the events). Events keep their notes together;
two events landing in the same slot merge. It only moves note onsets, never pitches. Use it for an A/B test: the rigid file against the
original (true to the detected times) and let the user hear both. needs numpy only."""
import json, sys, argparse, numpy as np
ap = argparse.ArgumentParser(); ap.add_argument('notes'); ap.add_argument('bpm', type=float); ap.add_argument('bar1', type=float)
ap.add_argument('--from', dest='t0', type=float, default=0); ap.add_argument('--snap'); ap.add_argument('--div', type=int); a = ap.parse_args()
d = json.load(open(a.notes)); N = sorted(d['notes'], key=lambda n: n['t']); B = 60 / a.bpm
ev = []
for n in N:
    if ev and n['t'] - ev[-1][-1]['t'] < 0.06: ev[-1].append(n)
    else: ev.append([n])
E = np.array([np.mean([n['t'] for n in e]) for e in ev]); sel = E >= a.t0
fits = {}
for name, div in (('quarter', 1), ('eighth', 2), ('eighth-triplet', 3), ('sixteenth', 4)):
    step = B / div; best = None
    for off in np.arange(-0.15, 0.15, 0.005):
        dev = ((E[sel] - a.bar1 - off + step / 2) % step) - step / 2; r = (float(np.mean(np.abs(dev))), off, float(np.mean(np.abs(dev) < 0.03)))
        if best is None or r[0] < best[0]: best = r
    fits[div] = best; print('%-15s step %.3f s: best offset %+.3f s, mean distance %.0f ms, within 30 ms: %.0f%%' % (name, step, best[1], best[0] * 1000, best[2] * 100))
div = a.div or next((k for k in (1, 2, 3, 4) if fits[k][2] >= 0.75), 4); print('grid used: %d steps per beat' % div)
if a.snap:
    step = B / div; off = fits[div][1]; moved = []; used = set(); out = []
    for e, t in zip(ev, E):
        k = round((t - a.bar1 - off) / step); tt = round(a.bar1 + off + k * step, 3)
        for n in e:
            if (k, n['pitch']) in used: continue
            used.add((k, n['pitch'])); moved.append(abs(tt - n['t'])); out.append(dict(n, t=tt, t_detected=n['t']))
    out.sort(key=lambda n: n['t'])
    for i, n in enumerate(out): n['id'] = i
    d['notes'] = out; json.dump(d, open(a.snap, 'w'))
    print('snapped %d -> %d notes; mean move %.0f ms, max %.0f ms' % (len(N), len(out), np.mean(moved) * 1000, max(moved) * 1000))
