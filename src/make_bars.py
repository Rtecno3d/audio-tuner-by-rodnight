# Pre-computes the bar animation of a WAV (16-bit) -> .bars : 14 bands x 15 frames/s, one byte each (dB, 0..60).
import cmath, math, sys, wave
from array import array
BANDS, FPS, N = 14, 15, 2048

def fft(a):
    n = len(a)
    if n == 1: return a
    e, o = fft(a[::2]), fft(a[1::2])
    t = [TW[n][k] * o[k] for k in range(n // 2)]
    return [e[k] + t[k] for k in range(n // 2)] + [e[k] - t[k] for k in range(n // 2)]

TW = {n: [cmath.exp(-2j * math.pi * k / n) for k in range(n // 2)] for n in (2 ** i for i in range(1, 12))}
win = [0.5 - 0.5 * math.cos(2 * math.pi * i / N) for i in range(N)]
w = wave.open(sys.argv[1], "rb")
assert w.getsampwidth() == 2
ch, rate = w.getnchannels(), w.getframerate()
pcm = array("h", w.readframes(w.getnframes()))
mono = [sum(pcm[i:i + ch]) / ch / 32768 for i in range(0, len(pcm), ch)]
edges = [45 * (15000 / 45) ** (i / BANDS) for i in range(BANDS + 1)]
frames = []
for f in range(int(len(mono) / rate * FPS)):
    c = int(f * rate / FPS)
    seg = [mono[(c + i) % len(mono)] * win[i] for i in range(N)]
    sp = fft([complex(v) for v in seg])
    row = []
    for b in range(BANDS):
        lo = max(1, int(edges[b] * N / rate)); hi = max(lo + 1, int(edges[b + 1] * N / rate))
        row.append(20 * math.log10(max(max(abs(sp[k]) for k in range(lo, min(hi, N // 2))) / (N / 4), 1e-6)))
    frames.append(row)
# each band is scaled to its own loudest moment, so every bar dances
top = [max(r[b] for r in frames) for b in range(BANDS)]
out = bytearray()
for r in frames:
    for b in range(BANDS):
        out.append(max(0, min(60, round(54 + (r[b] - top[b]) * 1.6))))
open(sys.argv[2], "wb").write(out)
print(len(frames), "quadros")
