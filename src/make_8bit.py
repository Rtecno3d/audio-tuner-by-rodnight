# Original 8-bit loop for Audio Tuner by Rodnight: 2 pulse channels, 4-bit triangle, noise. Pure synthesis.
import sys, wave
from array import array
R, BPM, BARS = 44100, 150, 16
STEP = 60 / BPM / 4
N = int(round(BARS * 16 * STEP * R))      # 25.6 s, loops cleanly
mix = [0.0] * N
hz = lambda m: 440.0 * 2 ** ((m - 69) / 12)

def pulse(step, dur, midi, duty, vol, decay=0.35):
    a, n, ph = int(step * STEP * R), int(dur * STEP * R * 0.92), 0.0
    for i in range(n):
        t = i / R
        v = round(15 * max(0.25, 1 - t / decay)) / 15       # 16 volume steps, like the old chips
        ph += hz(midi) * (1 + (0.006 if t > .15 and int(t * 12) % 2 else 0)) / R
        mix[(a + i) % N] += vol * v * (1 if ph % 1 < duty else -1)

def tri(step, dur, midi, vol):
    a, n, ph = int(step * STEP * R), int(dur * STEP * R * 0.9), 0.0
    for i in range(n):
        ph += hz(midi) / R
        k = int(ph * 32) % 32
        mix[(a + i) % N] += vol * ((k if k < 16 else 31 - k) / 7.5 - 1)

def noise(step, length, period, vol):
    a, n, reg, out = int(step * STEP * R), int(length * R), 1, 1
    for i in range(n):
        if i % period == 0:                                 # 15-bit shift register noise
            reg = reg >> 1 | ((reg ^ reg >> 1) & 1) << 14
            out = 1 if reg & 1 else -1
        mix[(a + i) % N] += vol * out * round(15 * (1 - i / n)) / 15

# C major, cheerful: C  G  Am  F | C  G  F  G
CH = [(48, (72, 76, 79)), (43, (71, 74, 79)), (45, (72, 76, 81)), (41, (69, 72, 77)),
      (48, (72, 76, 79)), (43, (71, 74, 79)), (41, (69, 72, 77)), (43, (71, 74, 79))]
MEL = [
    [(0, 2, 79), (2, 2, 84), (4, 3, 83), (7, 1, 84), (8, 2, 86), (10, 2, 84), (12, 4, 79)],
    [(0, 2, 74), (2, 2, 79), (4, 2, 83), (6, 4, 81), (10, 2, 79), (12, 2, 78), (14, 2, 79)],
    [(0, 3, 76), (3, 3, 81), (6, 2, 84), (8, 4, 83), (12, 2, 81), (14, 2, 76)],
    [(0, 2, 77), (2, 2, 81), (4, 4, 84), (9, 1, 81), (10, 2, 79), (12, 4, 77)],
    [(0, 1, 76), (1, 1, 79), (2, 2, 84), (5, 1, 84), (6, 2, 86), (8, 4, 88), (13, 3, 84)],
    [(0, 3, 86), (3, 3, 83), (6, 2, 79), (8, 2, 81), (10, 2, 83), (12, 4, 86)],
    [(0, 2, 84), (2, 2, 81), (4, 2, 77), (6, 2, 81), (8, 3, 84), (11, 1, 86), (12, 4, 84)],
    [(0, 2, 83), (2, 2, 79), (4, 2, 83), (6, 2, 86), (8, 1, 79), (9, 1, 81), (10, 1, 83), (11, 1, 86), (12, 3, 91)],
]
for bar in range(BARS):
    b, (root, ch) = bar * 16, CH[bar % 8]
    for s, d, m in MEL[bar % 8]:
        pulse(b + s, d, m, 0.5 if bar < 8 else 0.25, 0.20)
    for s in range(16):                                     # fast arpeggio instead of real chords
        pulse(b + s, 1, ch[s % 3] - 12, 0.125, 0.09, 0.12)
    for s in range(0, 16, 2):
        tri(b + s, 2, root + (12 if s % 4 else 0), 0.34)
    for s in (0, 8) if bar < 8 else (0, 6, 8): noise(b + s, .07, 24, 0.16)
    for s in (4, 12): noise(b + s, .12, 6, 0.17)
    for s in range(2, 16, 4): noise(b + s, .03, 1, 0.08)
g = 0.47 / max(map(abs, mix))
out = array("h", (int(v * g * 32767) for v in mix for _ in (0, 1)))
with wave.open(sys.argv[1], "wb") as w:
    w.setnchannels(2); w.setsampwidth(2); w.setframerate(R); w.writeframes(out.tobytes())
print(f"8-bit: {N / R:.2f}s")
