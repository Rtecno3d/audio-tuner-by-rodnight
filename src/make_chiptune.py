# Original 16-bit-console-style loop for Audio Tuner by Rodnight. Pure synthesis, no samples.
import math, random, struct, sys, wave
from array import array

R = 44100
BPM = 128
STEP = 60 / BPM / 4                  # sixteenth note
BARS = 16
N = int(round(BARS * 16 * STEP * R))  # exactly 30 s, loops cleanly
L, Rr = [0.0] * N, [0.0] * N
random.seed(7)

def hz(m): return 440.0 * 2 ** ((m - 69) / 12)

def note(step, dur, midi, kind, vol, pan=0.0, duty=0.5, vib=0.0):
    n0, n = int(step * STEP * R), int(dur * STEP * R)
    f, ph = hz(midi), 0.0
    gl, gr = vol * math.sqrt((1 - pan) / 2), vol * math.sqrt((1 + pan) / 2)
    rel = min(n, int(0.02 * R))
    lp = 0.0
    for i in range(n):
        t = i / R
        ph += f * (1 + vib * math.sin(2 * math.pi * 5.5 * t) * min(1, t * 4)) / R
        p = ph % 1.0
        if kind == "pulse":
            s = 1.0 if p < duty else -1.0
            e = 0.55 + 0.45 * math.exp(-t * 9)
        elif kind == "bass":                         # triangle plus a sine an octave down
            s = 4 * abs(p - 0.5) - 1 + 0.7 * math.sin(math.pi * ph)
            e = 0.7 + 0.3 * math.exp(-t * 6)
        else:                                        # soft pad / bell
            s = math.sin(2 * math.pi * ph + 1.6 * math.exp(-t * 7) * math.sin(4 * math.pi * ph))
            e = math.exp(-t * 3.5)
        lp += (s - lp) * 0.55                        # rounds the edges like a console DAC
        env = e * min(1, i / 60) * min(1, (n - i) / rel)
        k = (n0 + i) % N
        L[k] += lp * env * gl; Rr[k] += lp * env * gr

def drum(step, kind, vol):
    n0 = int(step * STEP * R)
    n = int({"kick": .22, "snare": .16, "hat": .045}[kind] * R)
    ph = prev = 0.0
    for i in range(n):
        t = i / R
        w = random.uniform(-1, 1)
        if kind == "kick":
            ph += (48 + 130 * math.exp(-t * 38)) / R
            s = math.sin(2 * math.pi * ph) * math.exp(-t * 13)
        elif kind == "snare":
            s = (0.7 * w + 0.5 * math.sin(2 * math.pi * 190 * t)) * math.exp(-t * 24)
        else:
            s = (w - prev) * 0.6 * math.exp(-t * 75)
        prev = w
        s *= vol * min(1, (n - i) / 200)
        k = (n0 + i) % N
        L[k] += s; Rr[k] += s

# D minor: Dm  Bb  Gm  A  |  Dm  C  Bb  A
CH = [(38, (62, 65, 69)), (34, (58, 62, 65)), (31, (55, 58, 62)), (33, (57, 61, 64)),
      (38, (62, 65, 69)), (36, (60, 64, 67)), (34, (58, 62, 65)), (33, (57, 61, 64))]
# melody per bar: (step, length, midi)
MEL = [
    [(0, 3, 81), (3, 1, 77), (4, 2, 74), (7, 1, 76), (8, 2, 77), (10, 2, 79), (12, 4, 76)],
    [(0, 2, 77), (2, 2, 74), (5, 3, 70), (8, 2, 74), (10, 2, 77), (12, 3, 82), (15, 1, 81)],
    [(0, 3, 79), (4, 2, 82), (6, 2, 79), (8, 3, 74), (12, 2, 77), (14, 2, 79)],
    [(0, 6, 76), (7, 1, 73), (8, 2, 76), (10, 2, 81), (12, 4, 85)],
    [(0, 2, 86), (3, 2, 81), (6, 2, 77), (8, 2, 79), (10, 1, 81), (11, 1, 79), (12, 4, 77)],
    [(0, 3, 76), (4, 1, 72), (5, 3, 79), (8, 4, 84), (13, 3, 79)],
    [(0, 2, 82), (2, 2, 81), (4, 2, 77), (6, 4, 74), (11, 1, 77), (12, 2, 79), (14, 2, 77)],
    [(0, 4, 81), (4, 2, 76), (6, 2, 73), (8, 1, 69), (9, 1, 73), (10, 1, 76), (11, 1, 81), (12, 4, 85)],
]
for bar in range(BARS):
    root, tri = CH[bar % 8]
    b = bar * 16
    for s in (0, 3, 6, 8, 11, 14):
        note(b + s, 2, root + (12 if s in (6, 14) else 0), "bass", 0.30)
    for s in range(16):
        note(b + s, 1, tri[(0, 1, 2, 1)[s % 4]] + (12 if s % 8 >= 4 else 0), "pulse", 0.075, -0.5 if s % 2 else 0.5, 0.25)
    for m in tri:
        note(b, 14, m, "bell", 0.08)
    for s, d, m in MEL[bar % 8]:
        note(b + s, d, m, "pulse", 0.15, 0.1, 0.5 if bar < 8 else 0.25, 0.006)
        if bar >= 8:
            note(b + s + 1.5, d, m, "pulse", 0.045, -0.7, 0.125)     # echo on the second pass
    for s in (0, 4, 8, 12) if bar >= 8 else (0, 6, 8):
        drum(b + s, "kick", 0.50)
    for s in (4, 12): drum(b + s, "snare", 0.26)
    for s in range(0, 16, 2): drum(b + s, "hat", 0.12 if s % 4 else 0.07)
    if bar % 8 == 7:
        for s in (13, 14, 15): drum(b + s, "snare", 0.20)

pk = max(max(map(abs, L)), max(map(abs, Rr)))
g = 0.80 / pk                          # headroom, so the EQ has room to work
out = array("h", (int(v * g * 32767) for pair in zip(L, Rr) for v in pair))
with wave.open(sys.argv[1], "wb") as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(R); w.writeframes(out.tobytes())
print(f"{N / R:.2f}s pico original {pk:.2f}")
