"""Play single notes from the recorded instrument samples in a General MIDI SoundFont (.sf2), by default the steel-string
acoustic guitar (preset 25). Reads only what that needs of the SF2 format; .sf3 (compressed) is not supported. Tested with FluidR3_GM."""
import struct
import numpy as np
from scipy.signal import resample_poly

PATH = '/usr/share/sounds/sf2/FluidR3_GM.sf2'
raw = smpl = phdr = pbag = pgen = inst = ibag = igen = shdr = None
C = {}

def load(path=PATH):
    """Read the SoundFont; call once before note() to use a file other than the default."""
    global raw, smpl, phdr, pbag, pgen, inst, ibag, igen, shdr
    raw = open(path, 'rb').read()
    assert raw[:4] == b'RIFF' and raw[8:12] == b'sfbk', f'{path} is not a SoundFont'

    def chunks(a, b):
        while a + 8 <= b:
            cid, size = raw[a:a + 4], struct.unpack_from('<I', raw, a + 4)[0]
            if cid == b'LIST': yield from chunks(a + 12, a + 8 + size)
            else: yield cid.decode(), (a + 8, size)
            a += 8 + size + (size & 1)

    C.clear(); C.update(chunks(12, len(raw)))

    def records(name, fmt):
        a, size = C[name]; n = struct.calcsize(fmt)
        return [struct.unpack_from(fmt, raw, a + i) for i in range(0, size, n)]

    phdr = records('phdr', '<20sHHHIII'); pbag = records('pbag', '<HH'); pgen = records('pgen', '<HH')
    inst = records('inst', '<20sH'); ibag = records('ibag', '<HH'); igen = records('igen', '<HH'); shdr = records('shdr', '<20sIIIIIBbHH')
    smpl = np.frombuffer(raw, '<i2', C['smpl'][1] // 2, C['smpl'][0])

def zones(bags, gens, first, last, key_gen):
    """Zones of one preset/instrument as dicts, with the global zone's settings filled in."""
    glob, out = {}, []
    for z in range(first, last):
        g = {op: val for op, val in gens[bags[z][0]:bags[z + 1][0]]}
        if key_gen in g: out.append({**glob, **g})
        elif z == first: glob = g
    return out

signed = lambda v: v - 65536 if v > 32767 else v
inside = lambda z, op, x: op not in z or (z[op] & 255) <= x <= (z[op] >> 8)

def preset_index(bank=0, program=25):
    return next(i for i, p in enumerate(phdr[:-1]) if p[2] == bank and p[1] == program)

def note(key, seconds, sr=44100, velocity=96, program=25):
    if raw is None: load()
    i = preset_index(program=program); found = []
    for pz in zones(pbag, pgen, phdr[i][3], phdr[i + 1][3], 41):
        if not (inside(pz, 43, key) and inside(pz, 44, velocity)): continue
        k = pz[41]
        found += [z for z in zones(ibag, igen, inst[k][1], inst[k + 1][1], 53) if inside(z, 43, key) and inside(z, 44, velocity)]
    assert found, f'no sample for key {key}'
    total = int(seconds * sr); out = np.zeros(total)
    for z in found:
        name, start, end, loop0, loop1, rate, root, corr, _, _ = shdr[z[53]]
        root = z[58] if z.get(58, 65535) < 128 else root
        semis = key - root + signed(z.get(51, 0)) + (signed(z.get(52, 0)) + corr) / 100
        step = rate / sr * 2 ** (semis / 12)                                   # source samples per output sample
        x = smpl[start:end].astype(float) / 32768
        pos = np.arange(total) * step
        if z.get(54, 0) & 1 and loop1 > loop0:                                  # looped tail
            a, b = loop0 - start, loop1 - start
            pos = np.where(pos < b, pos, a + np.mod(pos - a, b - a))
        y = np.interp(pos, np.arange(len(x)), x, right=0.0)
        decay = 2 ** (signed(z.get(36, 0)) / 1200) if 36 in z else 0            # volume envelope decay, seconds per 100 dB
        sustain = z.get(37, 0) / 10                                             # dB below peak
        if decay > 0.01 and sustain > 0:
            y *= 10 ** (-np.minimum(np.arange(total) / sr * 100 / decay, sustain) / 20)
        out += y * 10 ** (-z.get(48, 0) / 10 * 0.4 / 20)
    return out / len(found)
