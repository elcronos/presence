"""soundmix.py view.json out.wav seconds [birds.wav] : the clip's sound, from real recordings, heard from where the viewer stands.
Steps land on the walk model's footfalls and use the surface underfoot. Breeze and birds come from the garden: dull and faint deep in the room, open outside.
"""

import os

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import sys, json, wave
import numpy as np

S = ROOT + "/film/data/sound/"
SR = 48000
P = json.load(open(sys.argv[1]))
T = float(sys.argv[3])
N = int(T * SR)
rg = np.random.default_rng(4)


def load(f):
    w = wave.open(f)
    r = w.getframerate()
    x = np.frombuffer(w.readframes(w.getnframes()), np.int16).reshape(-1, w.getnchannels()).mean(1) / 32768.0
    m = int(len(x) * SR / r)
    return np.interp(np.arange(m) * r / SR, np.arange(len(x)), x)


def filt(x, lo=0, hi=1e9, o=2):
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1 / SR)
    X *= 1 / (1 + (f / hi) ** (2 * o)) ** 0.5
    if lo:
        X *= (f / lo) ** o / (1 + (f / lo) ** (2 * o)) ** 0.5
    return np.fft.irfft(X, len(x))


def bed(
    x, n, fade=1.2
):  # one recording laid end over end with equal-power joins, starting at different places
    k = int(fade * SR)
    x = x - x.mean()
    L = len(x) - k
    y = np.zeros(n + 2 * len(x))
    w = np.ones(len(x))
    r = np.sin(np.linspace(0, np.pi / 2, k))
    w[:k] = r
    w[-k:] = r[::-1]
    i = 0
    while i < n + k:
        y[i : i + len(x)] += x * w
        i += L
    return y[k : k + n]


F = P["frames"]
ft = np.array([f["t"] for f in F])
eye = np.array([f["eye"] for f in F])
q = np.array([f["q"] for f in F])
t = np.arange(N) / SR
fx, fz = -(2 * (q[:, 0] * q[:, 2] + q[:, 3] * q[:, 1])), -(1 - 2 * (q[:, 0] ** 2 + q[:, 1] ** 2))
fine = lambda v: np.interp(t, ft, v)
z = eye[:, 2]
out = 1 / (1 + np.exp((z + 0.05) / 0.42))
out = np.maximum(out, 0.30 * np.exp(-np.maximum(z, 0) / 3.2))
O = fine(out)  # how much of the garden reaches the ear; the door stands open


def pan(src):  # level difference between the ears for a source at src, head shadow only
    d = np.array(src)[None] - eye[:, [0, 2]]
    d /= np.linalg.norm(d, axis=1)[:, None]
    h = np.c_[fx, fz] / np.hypot(fx, fz)[:, None]
    s = h[:, 0] * d[:, 1] - h[:, 1] * d[:, 0]
    return fine(s)


def place(x, s, wide=0.5):
    g = np.clip(s * wide, -0.8, 0.8)
    return np.c_[x * np.sqrt((1 - g) / 2), x * np.sqrt((1 + g) / 2)] * 1.414


def garden(x):
    dull = filt(x, 0, 1100, 1)
    return dull * np.sqrt(O) * (1 - O) + x * O


rms = lambda x: np.sqrt((x**2).mean()) + 1e-9
db = lambda v: 10 ** (v / 20)
mix = np.zeros((N, 2))
light = load(S + "1-51035-A-16.wav")
wood = load(S + "3-136608-A-16.wav")
b1 = filt(bed(light, N), 70, 9000)
b2 = filt(bed(np.roll(wood, SR), N), 180, 7000)
gust = 0.75 + 0.25 * np.sin(2 * np.pi * t / 9.3 + 1) * np.sin(2 * np.pi * t / 5.1)
mix += place(garden(b1 / rms(b1) * db(-41) * gust), pan((-1, -6)), 0.25) + place(
    garden(b2 / rms(b2) * db(-40) * gust**2), pan((-3.3, -5.2)), 0.45
)
if len(sys.argv) > 4:
    b = filt(load(sys.argv[4]), 350, 12000)
    b = b[:N] if len(b) >= N else bed(b, N)
    mix += place(garden(b / rms(b) * db(-37)), pan((5, -14)), 0.6)
r = np.cumsum(rg.normal(size=N))
r = filt(r - r.mean(), 40, 220)
mix += (r / rms(r) * db(-56) * (1 - 0.7 * O))[:, None]


def cut(f, ts, pre=0.045, length=0.40):
    x = filt(load(S + f), 55, 11000)
    o = []
    for a in ts:
        k = x[max(0, int((a - pre) * SR)) : int((a + length) * SR)].copy()
        n = int(0.02 * SR)
        k[:n] *= np.linspace(0, 1, n)
        e = int(0.16 * SR)
        k[-e:] *= np.linspace(1, 0, e) ** 1.5
        o.append(k / (np.abs(k).max() + 1e-9))
    return o


sets = dict(
    wood=(cut("4-198962-B-25.wav", [0.61, 1.23, 1.83, 2.46, 3.13, 3.79, 4.37]), -19),
    stone=(cut("5-244310-A-25.wav", [0.96, 1.53, 2.61, 3.39, 3.97]), -23),
    grass=(cut("4-194979-A-25.wav", [0.54, 1.34, 1.85, 2.49, 3.11, 4.03], 0.08, 0.46), -22),
)
last = -1
for k, s in enumerate(P["steps"]):
    if s > T - 0.05:
        continue  # a clip shorter than the walk
    zz = np.interp(s, ft, z)
    kind = "wood" if zz > 0 else "stone" if zz > -3 else "grass"
    bank, lv = sets[kind]
    i = int(rg.integers(len(bank)))
    i = (i + 1) % len(bank) if i == last else i
    last = i
    x = bank[i] * db(lv + rg.normal(0, 1.3))
    a = int((s - 0.045) * SR)
    x = x[: max(0, N - a)]
    L = np.c_[x, x] * np.array([1.08, 0.93] if k % 2 else [0.93, 1.08])
    mix[a : a + len(x)] += L
    if kind == "wood":  # a few early reflections off the walls and ceiling, then a short tail
        for dt, gn in (
            (0.011, 0.28),
            (0.019, 0.22),
            (0.031, 0.15),
            (0.047, 0.10),
            (0.071, 0.06),
            (0.103, 0.035),
        ):
            j = a + int(dt * SR)
            y = (filt(x, 0, 2600, 1) if len(x) else x) * gn
            y = y[: max(0, N - j)]
            mix[j : j + len(y)] += np.c_[y, y[::-1] * 0 + y] * np.array(
                [1, 0.8] if dt * 1000 % 2 > 1 else [0.8, 1]
            )
n = int(0.4 * SR)
mix[:n] *= np.linspace(0, 1, n)[:, None]
mix[-n:] *= np.linspace(1, 0, n)[:, None]
m = np.abs(mix).max()
mix *= 0.5 / m
w = wave.open(sys.argv[2], "wb")
w.setnchannels(2)
w.setsampwidth(2)
w.setframerate(SR)
w.writeframes((mix * 32767).astype("<i2").tobytes())
w.close()
seg = lambda a, b: round(20 * np.log10(rms(mix[int(a * SR) : int(b * SR)])), 1) if a < T else None
print("peak", round(float(m), 2), "level dB: seated", seg(1, 4), "doorway", seg(10, 11), "lawn", seg(17, 20))
print(
    [
        (s, "wood" if np.interp(s, ft, z) > 0 else "stone" if np.interp(s, ft, z) > -3 else "grass")
        for s in P["steps"]
    ]
)
