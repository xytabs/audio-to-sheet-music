#!/usr/bin/env python3
"""Find notes that do not follow the song's timing pattern (a steady eighth/sixteenth grid). A real part with a steady pulse has
onsets within ~15-30 ms of the grid; a note half a step off is usually a ringing note re-detected late, not music.
usage: off_grid.py NOTES.json BPM BAR1_SECONDS [--sub 2] [--tol 0.2] [--remove OUT.json] [--ids 12,40]
--sub = grid steps per beat (2 = eighths). Prints clusters (onsets within 60 ms) more than --tol steps from the grid, after removing the
part's own constant offset (the median). --remove writes a copy without the listed --ids (default: nothing is removed; decide by listening
or by whether the audio shows new energy at the onset). Needs only python3 + numpy."""
import json, sys, argparse, numpy as np
ap = argparse.ArgumentParser(); ap.add_argument('notes'); ap.add_argument('bpm', type=float); ap.add_argument('bar1', type=float)
ap.add_argument('--sub', type=int, default=2); ap.add_argument('--tol', type=float, default=0.2); ap.add_argument('--remove'); ap.add_argument('--ids'); a = ap.parse_args()
d = json.load(open(a.notes)); N = sorted(d['notes'], key=lambda n: n['t']); E = 60 / a.bpm / a.sub
cl = []
for n in N:
    if cl and n['t'] - cl[-1][0]['t'] < 0.06: cl[-1].append(n)
    else: cl.append([n])
dev = np.array([((min(x['t'] for x in c) - a.bar1) / E + 0.5) % 1 - 0.5 for c in cl]); med = np.median(dev); sd = 1.4826 * np.median(np.abs(dev - med))
print('%d clusters; part is %+.0f ms from the grid; spread %.0f ms' % (len(cl), med * E * 1000, sd * E * 1000))
for c, v in zip(cl, dev):
    if abs(v - med) > a.tol: print('off grid %+.2f step  t=%.3f  ids=%s  pitches=%s' % (v - med, min(x['t'] for x in c), [x['id'] for x in c], sorted(x['pitch'] for x in c)))
if a.remove and a.ids:
    rm = {int(i) for i in a.ids.split(',')}; d['notes'] = [dict(n, id=i) for i, n in enumerate([n for n in N if n['id'] not in rm])]; json.dump(d, open(a.remove, 'w')); print('wrote', a.remove)
