#!/usr/bin/env python3
"""Turn piano (or any polyphonic) notes into guitar CHORD SHAPES, so the demo plays the sound of a chord, not a pile of notes.
usage: voice_chords.py NOTES.json OUT.json [--capo N] [--section A B] [--open 40,45,50,55,59,64] [--maxfret 9] [--min-notes 3] [--window 0.08]
Notes that start within --window seconds of each other and number >= --min-notes form a chord. For each, every shape is tried
(contiguous strings, hand span <= 3 frets, only frets whose pitch class is in the source chord) and the best-scoring one is written
as one string per note, all at the same time. Smaller groups stay plain notes (make_demo.py finds their fingering).
Pitches in the output are SOUNDING pitches, so render with the same --capo. Needs only numpy-free python3."""
import argparse, json, itertools
ap = argparse.ArgumentParser(); ap.add_argument('notes'); ap.add_argument('out'); ap.add_argument('--capo', type=int, default=0)
ap.add_argument('--section', type=float, nargs=2); ap.add_argument('--open', default='40,45,50,55,59,64'); ap.add_argument('--maxfret', type=int, default=9)
ap.add_argument('--ease', type=float, default=0.0, help='weight of playing difficulty against sound match (0 = sound only; 0.5-1.0 = easier)')
ap.add_argument('--stick', type=float, default=0.0, help='keep the previous shape if it scores within this much of the best')
ap.add_argument('--span', type=int, default=3, help='widest hand span in frets')
ap.add_argument('--reuse', type=float, default=0.0, help='reuse a shape already used earlier if it scores within this much of the best new shape (repeated chords then get the same fingering)')
ap.add_argument('--stats', action='store_true')
ap.add_argument('--min-notes', type=int, default=3); ap.add_argument('--window', type=float, default=0.08); a = ap.parse_args()
OPEN = [int(x) + a.capo for x in a.open.split(',')]; NS = len(OPEN)
NAMES = 'C C# D D# E F F# G G# A A# B'.split()
TEMPL = {'': (0, 4, 7), 'm': (0, 3, 7), 'sus4': (0, 5, 7), 'sus2': (0, 2, 7), '7': (0, 4, 7, 10), 'maj7': (0, 4, 7, 11), 'm7': (0, 3, 7, 10), '6': (0, 4, 7, 9), '5': (0, 7)}

def shape_name(pitches):
    pcs = {p % 12 for p in pitches}; bass = min(pitches) % 12; best = None
    for r in range(12):
        for q, t in TEMPL.items():
            tp = {(r + i) % 12 for i in t}; sc = len(pcs & tp) - 0.6 * len(pcs - tp) - 0.4 * len(tp - pcs) + (0.3 if r == bass else 0)
            if best is None or sc > best[0]: best = (sc, r, q)
    _, r, q = best; return NAMES[r] + q + ('' if r == bass else '/' + NAMES[bass])

def fidelity(snd, ps, w, pcs, bass, top, mx):
    sc = 0.0
    for p in ps:
        if p in snd: sc += 1.0 * (0.4 + 0.6 * w[p] / mx)
        elif p % 12 in {x % 12 for x in snd}: sc += 0.55
    sc += 2.0 if min(snd) % 12 == bass % 12 else 0
    sc += 0.6 if min(snd) == bass else 0
    sc += 1.5 if max(snd) % 12 == top % 12 else 0
    sc += 0.6 if max(snd) == top else 0
    sc -= 1.5 * sum(1 for x in snd if x % 12 not in pcs)
    sc += 0.25 * len(snd) - (1.0 if len(snd) < 4 else 0)
    return sc

def difficulty(combo):
    """combo = list of frets on contiguous strings (0 = open). Higher = harder to play."""
    fr = [f for f in combo if f > 0]; d = 0.0
    d += 0.6 * len(fr)                                   # fingers pressed
    if fr: d += 0.5 * (max(fr) - min(fr))                # hand span
    if fr: d += 0.25 * max(0, max(fr) - 3)               # high up the neck
    if len(fr) >= 4: d += 1.0                            # needs a barre or a stretch
    if len(fr) >= 3 and len(set(fr)) == 1: d += 0.8      # a barre
    d -= 0.3 * sum(1 for f in combo if f == 0)           # open strings are easy
    return d

def voice(group, prev):
    """group = [(pitch, vel)] -> (list of (string, fret), fidelity, difficulty) or None."""
    ps = sorted(set(p for p, _ in group)); w = {}
    for p, v in group: w[p] = max(w.get(p, 0), v)
    pcs = {p % 12 for p in ps}; bass, top = ps[0], ps[-1]; mx = max(w.values())
    opts = [[f for f in range(a.maxfret + 1) if (OPEN[s] + f) % 12 in pcs] for s in range(NS)]
    best = None; cand = {}
    for s0 in range(NS):
        for s1 in range(s0 + 2, NS):                      # at least 3 strings
            rng = range(s0, s1 + 1)
            for combo in itertools.product(*[opts[s] for s in rng]):
                fr = [f for f in combo if f > 0]
                if fr and max(fr) - min(fr) > a.span: continue
                snd = [OPEN[s] + f for s, f in zip(rng, combo)]
                fid = fidelity(snd, ps, w, pcs, bass, top, mx); dif = difficulty(combo)
                sc = fid - a.ease * dif
                if prev and fr:
                    pf = [f for _, f in prev if f > 0]
                    if pf: sc -= 0.05 * abs(sum(fr) / len(fr) - sum(pf) / len(pf))
                key = tuple(zip(rng, combo)); cand[key] = (sc, fid, dif)
                if best is None or sc > best[0]: best = (sc, key, fid, dif)
    if not best: return None
    if a.reuse > 0 and LIB:                               # a shape used before, if it is nearly as good, so repeats are fingered the same
        bl = None
        for key in LIB:
            snd = [OPEN[s] + f for s, f in key]
            fid = fidelity(snd, ps, w, pcs, bass, top, mx); dif = difficulty([f for _, f in key]); sc = fid - a.ease * dif
            if bl is None or sc > bl[0]: bl = (sc, key, fid, dif)
        if bl and bl[0] >= best[0] - a.reuse: return list(bl[1]), bl[2], bl[3]
    if prev and a.stick > 0 and a.reuse <= 0:                              # keep the hand where it is when the new chord is nearly as well covered
        pk = tuple(prev)
        if pk in cand and cand[pk][0] >= best[0] - a.stick: return list(pk), cand[pk][1], cand[pk][2]
        # same shape with other string range is not tried: a shape must also be valid for this chord's pitch classes
    if best[1] not in LIB: LIB.append(best[1])
    return list(best[1]), best[2], best[3]

LIB = []
d = json.load(open(a.notes)); notes = sorted(d['notes'], key=lambda n: n['t'])
if a.section: notes = [n for n in notes if a.section[0] <= n['t'] < a.section[1]]
groups = []
for n in notes:
    if groups and n['t'] - groups[-1][0]['t'] < a.window: groups[-1].append(n)
    else: groups.append([n])
out = []; prev = None; nchord = 0; FID = []; DIF = []; NFR = []; MXF = []
starts = [min(n['t'] for n in g) for g in groups]
for gi, g in enumerate(groups):
    t = min(n['t'] for n in g); nxt = starts[gi + 1] if gi + 1 < len(groups) else t + 3.0
    ln = round(min(max(n.get('len', n.get('dur', 1.0)) for n in g), max(nxt - t, 0.4) + 1.2, 2.8), 2)
    if len(g) < a.min_notes:
        for n in g: out.append(dict(n, len=round(min(n.get('len', n.get('dur', 1.0)), 2.8), 2)))
        continue
    r = voice([(n['pitch'], n.get('vel', 70)) for n in g], prev); v = r[0] if r else None
    if not v:                                           # no shape fits: keep the plain notes
        out.extend(dict(n) for n in g)
        continue
    nchord += 1; prev = v; FID.append(r[1]); DIF.append(r[2]); NFR.append(sum(1 for _, f in v if f > 0)); MXF.append(max([f for _, f in v] + [0])); snd = [OPEN[s] + f for s, f in v]; nm = shape_name(snd)
    sh = ''.join('x' if i not in dict(v) else (str(dict(v)[i]) if dict(v)[i] < 10 else '(%d)' % dict(v)[i]) for i in range(NS))
    for k, (s, f) in enumerate(v):
        out.append(dict(t=round(t, 3), pitch=OPEN[s] + f, string=s, fret=f, tier='A', checked=True, chord=nm + (' capo %d' % a.capo if a.capo else ''),
                        shape=sh, first=(k == 0), len=ln, vel=0.5, src='voiced', alts=[]))
out.sort(key=lambda n: (n['t'], n.get('string', 9)))
for i, n in enumerate(out): n['id'] = i
d['notes'] = out; json.dump(d, open(a.out, 'w'))
if a.stats and FID: print('shapes used %d;' % len({o.get('shape') for o in out if o.get('first')}), end=' '); print('SCORE fid %.2f diff %.2f fingers %.2f maxfret %d changes %d' % (sum(FID)/len(FID), sum(DIF)/len(DIF), sum(NFR)/len(NFR), max(MXF), sum(1 for i in range(1,len(out)) if out[i].get('first') and out[i].get('shape') != next((o.get('shape') for o in reversed(out[:i]) if o.get('first')), None))))
print(len(notes), 'source notes ->', len(out), 'notes;', nchord, 'chords voiced')
