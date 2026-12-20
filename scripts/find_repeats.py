#!/usr/bin/env python3
"""Find which parts of a song are the same as earlier parts, by HARMONY and RHYTHM (not exact pitches: the melody on top
varies between repeats, exact-pitch matching missed real repeats on Over My Head).
usage: find_repeats.py NOTES.json BPM BAR1_SECONDS --from T0 --to T1 [--thr 0.88] [--min-bars 4] [--named "A=4.72:17.13,D=21.27:33.68"] [--marks OUT.json]
Every 2-bar block in [T0,T1) is compared with every EARLIER 2-bar block of the song (score = 0.5*chroma cosine + 0.5*rhythm cosine,
1.0 = identical). Runs of consecutive bars that match the same earlier bars (same offset, score >= --thr) become sections.
Prints them, and with --marks writes a list for make_demo.py --marks (coloured bands + caption). It never changes notes.
Needs only python3 + numpy. Not ear-verified: on Over My Head the user confirmed the matches that were forced."""
import json, argparse, numpy as np
ap = argparse.ArgumentParser(); ap.add_argument('notes'); ap.add_argument('bpm', type=float); ap.add_argument('bar1', type=float)
ap.add_argument('--from', dest='t0', type=float, default=0); ap.add_argument('--to', dest='t1', type=float, default=1e9)
ap.add_argument('--thr', type=float, default=0.88); ap.add_argument('--min-bars', type=int, default=4); ap.add_argument('--named', default='')
ap.add_argument('--marks'); a = ap.parse_args()
BAR = 4 * 60 / a.bpm; B0 = a.bar1; N = json.load(open(a.notes))['notes']; END = max(n['t'] for n in N)
nbars = int((END - B0) // BAR) + 1
def feat(b, L=2):
    ch = np.zeros(12); rh = np.zeros(8 * L)
    for n in N:
        k = (n['t'] - B0 + 0.05) / BAR - (b - 1)
        if 0 <= k < L: ch[n['pitch'] % 12] += 1.0; rh[int(round(k * 8 - 0.4)) % (8 * L)] += 1
    return ch, rh
cos = lambda x, y: (x @ y) / (np.linalg.norm(x) * np.linalg.norm(y) + 1e-9)
F = {b: feat(b) for b in range(1, nbars)}
sim = lambda i, j: 0.5 * cos(F[i][0], F[j][0]) + 0.5 * cos(F[i][1], F[j][1])
tb = lambda b: B0 + (b - 1) * BAR - 0.05                      # bar b starts here (the piano plays ~30 ms early)
bar_of = lambda t: int((t - B0 + 0.05) // BAR) + 1
jlo, jhi = max(3, bar_of(a.t0)), min(nbars - 1, bar_of(a.t1))
ok = lambda b: sum(1 for n in N if tb(b) <= n['t'] < tb(b + 2)) >= 4                 # block has notes
cand = []                                                                               # (offset, first bar, last bar, scores)
for d in range(2, jhi):
    for ph in (0, 1):                                   # blocks are 2 bars: try both phases so a chord change on an odd bar does not break the run
        run = None
        for j in range(jlo + ph, jhi, 2):
            i = j - d
            good = i >= 1 and ok(i) and ok(j) and sim(i, j) >= a.thr
            if not good and d == 2 and i >= 1 and ok(i) and ok(j):          # the same 2 bars played again straight away: the chords may shift a little, the rhythm is what repeats
                good = cos(F[i][1], F[j][1]) >= 0.90 and cos(F[i][0], F[j][0]) >= 0.45
            if good:
                if run: run['j1'] = j; run['s'].append(sim(i, j))
                else: run = dict(d=d, j0=j, j1=j, s=[sim(i, j)])
            elif run: cand.append(run); run = None
        if run: cand.append(run)
cand = [r for r in cand if r['j1'] - r['j0'] + 2 >= a.min_bars]
cand.sort(key=lambda r: (-(r['j1'] - r['j0']), -np.mean(r['s'])))                      # longest first
runs = []; taken = set()
for r in cand:
    bars = set(range(r['j0'], r['j1'] + 2))
    if len(bars & taken) > 1: continue
    taken |= bars; runs.append(r)
runs.sort(key=lambda r: r['j0'])   # j1 = start of the last 2-bar block, so a run covers bars j0 .. j1+1
named = []
for p in [x for x in a.named.split(',') if x]:
    k, r = p.split('='); u, v = r.split(':'); named.append((k, float(u), float(v)))
def name_of(t):
    for k, u, v in named:
        if u - 0.5 <= t <= v + 0.5: return k
    return None
PAL = [[251, 191, 36], [56, 189, 248], [52, 211, 153], [244, 114, 182], [167, 139, 250], [251, 146, 60]]
colour = {}; marks = []
print('sections in %.1f-%.1f s that match earlier parts (2-bar blocks, harmony + rhythm, >= %.2f):' % (a.t0, a.t1, a.thr))
for r in runs:
    nb = r['j1'] - r['j0'] + 2
    if nb < a.min_bars: continue
    j0, j1 = r['j0'], r['j1'] + 2; i0, i1 = j0 - r['d'], j1 - r['d']
    t0, t1 = tb(j0), tb(j1); s0, s1 = tb(i0), tb(i1)
    nm = name_of(s0 + 0.2)
    key = nm or ('%.0f' % s0); colour.setdefault(key, PAL[len(colour) % len(PAL)])
    lab = 'SECTION %s (same as %.1f-%.1f s)' % (nm, s0 + 0.05, s1 + 0.05) if nm else 'same as %.1f-%.1f s' % (s0 + 0.05, s1 + 0.05)
    print('  %6.1f-%6.1f s (bars %d-%d) = %6.1f-%6.1f s (bars %d-%d)   mean %.2f  min %.2f' % (t0 + 0.05, t1 + 0.05, j0, j1 - 1, s0 + 0.05, s1 + 0.05, i0, i1 - 1, np.mean(r['s']), min(r['s'])))
    marks.append(dict(t0=round(t0, 3), t1=round(t1, 3), label=lab, color=colour[key]))
if a.marks: json.dump(marks, open(a.marks, 'w'), indent=1); print('wrote', a.marks)
