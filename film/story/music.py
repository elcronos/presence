"""music.py out.wav seconds : a calm bed for the explaining part of the story video, made from nothing but sine waves.
Slow chords that never come round twice, a few soft notes on top, a long tail. The last chord comes to rest just before the walk's own sound returns.
"""

import sys, numpy as np
from scipy.io import wavfile
from scipy.signal import fftconvolve

SR = 48000
T = float(sys.argv[2])
n = int(T * SR)
g = np.random.default_rng(5)
hz = lambda m: 440 * 2 ** ((m - 69) / 12)
dry = np.zeros((n + SR * 8, 2))


def note(m, t0, long, amp, rise, fall, parts, pan):
    k = int(long * SR)
    t = np.arange(k) / SR
    e = np.clip(t / rise, 0, 1) ** 1.5 * np.clip((long - t) / fall, 0, 1) ** 1.8
    i = int(t0 * SR)
    for h, a in parts:
        for s in (-1, 1):  # two voices a hair apart, one to each side: a slow shimmer
            w = np.sin(2 * np.pi * hz(m) * h * (1 + s * 0.0011) * t + g.uniform(0, 6.28)) * e * a * amp
            for c in (0, 1):
                dry[i : i + k, c] += (w * (0.5 + 0.32 * s * (1 if c else -1) + (pan if c else -pan)))[
                    : max(0, len(dry) - i)
                ]


chords = [
    (38, 57, 62, 66, 69),
    (35, 54, 62, 66, 73),
    (43, 55, 62, 66, 71),
    (40, 55, 59, 66, 71),
    (42, 57, 61, 64, 69),
    (43, 59, 62, 69, 74),
    (33, 57, 61, 64, 71),
    (38, 54, 57, 64, 69),
]
step = T / len(chords)
soft = [(1, 1.0), (2, 0.30), (3, 0.10), (4, 0.03)]
for i, c in enumerate(chords):
    for j, m in enumerate(c):
        note(
            m,
            max(0, i * step - 1.2) + j * 0.12,
            step + 3.4,
            0.050 if j else 0.085,
            2.2,
            3.2,
            soft,
            (j - 2) * 0.08,
        )
t = 3.0
high = [74, 78, 81, 76, 73, 83, 78, 71, 76, 81, 85, 74, 79, 78]
i = 0
while t < T - 6:
    note(
        high[i % 14] if i < 14 else 74,
        t,
        4.5,
        0.030 * g.uniform(0.7, 1.1),
        0.03,
        4.3,
        [(1, 1.0), (2, 0.22), (3.01, 0.05)],
        g.uniform(-0.25, 0.25),
    )
    t += g.uniform(2.6, 5.2)
    i += 1
q = np.arange(int(3.5 * SR)) / SR
out = []
for c in (0, 1):
    r = g.normal(0, 1, len(q)) * np.exp(-q * 1.9)
    r = np.convolve(r, np.ones(14) / 14, "same")
    r /= np.sqrt((r**2).sum())
    out.append(dry[:n, c] * 0.75 + fftconvolve(dry[:n, c], r)[:n] * 0.45)
a = np.stack(out, 1)
u = np.arange(n) / SR
a *= (np.clip(u / 1.2, 0, 1) * np.clip((T - u) / 1.6, 0, 1))[:, None]
a *= 0.22 / np.abs(a).max()
wavfile.write(sys.argv[1], SR, (a * 32767).astype(np.int16))
print("MUSIC", round(T, 2), "s, notes", i)
