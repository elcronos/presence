"""povgaze.py walk.json plan.json out.json : turns the simulated route into the view of a person.
The simulation gives where the eyes are carried. People look by settling on things and jumping between them, so the view holds each target (steadied
against the head's own movement) and then turns quickly to the next. On top come steps, sway, breathing and small drift. Blinks are written beside it.
"""

import json, sys, math
import numpy as np

W = json.load(open(sys.argv[1]))["frames"]
P = json.load(open(sys.argv[2]))
H = 1 / 120
T = P["length"]
t = np.arange(0, T + H, H)
rs = np.random.RandomState(4)
ts = np.array([f["t"] for f in W])
E = np.array([f["eye"] for f in W])
w = np.array(P["warp"])
s = np.interp(t, w[:, 0], w[:, 1])


def smooth(x, sig):
    n = int(sig * 4 / H)
    k = np.exp(-0.5 * (np.arange(-n, n + 1) * H / sig) ** 2)
    k /= k.sum()
    return np.stack([np.convolve(np.pad(c, n, "edge"), k, "valid") for c in np.atleast_2d(x.T)], 1).squeeze()


s = smooth(s[:, None], 0.1)
e = np.stack([np.interp(s, ts, E[:, k]) for k in range(3)], 1)
e = np.stack([smooth(e[:, 0:1], 0.16), smooth(e[:, 1:2], 0.2), smooth(e[:, 2:3], 0.16)], 1)
v = np.linalg.norm(np.gradient(e[:, [0, 2]], H, axis=0), axis=1)
up = np.clip((e[:, 1] - 1.45) / 0.12, 0, 1)
v = v * up
g = np.clip(smooth(v[:, None], 0.12) / 1.2, 0, 1.1)
n = np.cumsum(v * H) / 0.66 + 0.25
amp = np.interp(n, np.arange(60), 1 + 0.16 * rs.randn(60))
TAU = 2 * math.pi
side = np.stack([-np.gradient(e[:, 2]), np.gradient(e[:, 0])], 1)
side = smooth(side, 0.15)
side /= np.maximum(np.linalg.norm(side, axis=1), 1e-9)[:, None]
e[:, 1] += -0.019 * g * amp * np.cos(TAU * n) + 0.0025 * np.sin(TAU * 0.24 * t)
sw = 0.017 * g * amp * np.sin(math.pi * n)
e[:, 0] += side[:, 0] * sw
e[:, 2] += side[:, 1] * sw


def noise(sig):
    x = smooth(rs.randn(len(t) + 0)[:, None], sig)
    return x / x.std()


G = P["gaze"]
mj = lambda u: (lambda u: u * u * u * (10 - 15 * u + 6 * u * u))(np.clip(u, 0, 1))
ang = []
for _, _, p in G:
    d = np.array(p) - e
    ang.append(
        np.stack(
            [np.unwrap(np.arctan2(d[:, 0], -d[:, 2])), np.arctan2(d[:, 1], np.hypot(d[:, 0], d[:, 2]))], 1
        )
    )
a = ang[0].copy()
for k in range(1, len(G)):
    A = ang[k].copy()
    i0 = int(np.clip(G[k][0] / H, 0, len(t) - 1))
    A[:, 0] += np.round((a[i0, 0] - A[i0, 0]) / TAU) * TAU
    u = mj((t - G[k][0]) / G[k][1])[:, None]
    a = a * (1 - u) + A * u
yaw, pit = a.T
rate = smooth(np.gradient(yaw, H)[:, None], 0.05)
D = math.pi / 180
yaw = yaw + D * (0.55 * g * amp * np.sin(math.pi * n + 0.5) + 0.22 * noise(0.5) + 0.05 * noise(0.08))
hit = np.mod(n, 1) * 0.55
pit = pit + D * (
    0.50 * g * amp * np.cos(TAU * n + 0.7)
    - 0.30 * g * np.exp(-hit / 0.07) * np.sin(hit * 55)
    + 0.13 * np.sin(TAU * 0.24 * t + 1)
    + 0.18 * noise(0.6)
    + 0.04 * noise(0.08)
)
rol = D * (0.60 * g * amp * np.sin(math.pi * n + 0.25) + 0.22 * noise(0.8)) + 0.022 * np.clip(rate, -2, 2)


def close(x):  # lid closure: about 75 ms down, a moment shut, 160 ms up
    return np.where(
        x < 0, 0, np.where(x < 0.075, mj(x / 0.075), np.where(x < 0.10, 1, 1 - mj((x - 0.10) / 0.16)))
    )


bl = np.zeros(len(t))
for b in P["blink"]:
    bl = np.maximum(bl, close(t - b))
cy, sy, cp, sp, cr, sr = np.cos(yaw), np.sin(yaw), np.cos(pit), np.sin(pit), np.cos(rol), np.sin(rol)
F = np.stack([sy * cp, sp, -cy * cp], 1)
R0 = np.stack([cy, 0 * cy, sy], 1)
U0 = np.cross(R0, F)
R1 = R0 * cr[:, None] + U0 * sr[:, None]
U1 = U0 * cr[:, None] - R0 * sr[:, None]


def quat(R):
    m = R
    q = []
    for r, u, f in zip(*m):
        M = np.stack([r, u, -f], 1)
        tr = np.trace(M)
        if tr > 0:
            k = math.sqrt(tr + 1) * 2
            q.append([(M[2, 1] - M[1, 2]) / k, (M[0, 2] - M[2, 0]) / k, (M[1, 0] - M[0, 1]) / k, k / 4])
        else:
            i = int(np.argmax(np.diag(M)))
            j, l = (i + 1) % 3, (i + 2) % 3
            k = math.sqrt(max(1e-12, 1 + M[i, i] - M[j, j] - M[l, l])) * 2
            z = [0] * 4
            z[i] = k / 4
            z[3] = (M[l, j] - M[j, l]) / k
            z[j] = (M[j, i] + M[i, j]) / k
            z[l] = (M[l, i] + M[i, l]) / k
            q.append(z)
    q = np.array(q)
    for i in range(1, len(q)):
        if q[i] @ q[i - 1] < 0:
            q[i] = -q[i]
    return q


q = quat((R1, U1, F))
if (
    "pin" in P
):  # [when, view.json, moment there, seconds] : pass through a stored view exactly, so that a still of it can be laid over the film
    import os

    tp, fn, t0_, r_ = P["pin"]
    Z = min(
        json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", fn)))["frames"],
        key=lambda f: abs(f["t"] - t0_),
    )
    k = mj(1 - np.abs(t - tp) / r_)[:, None]
    qz = np.array(Z["q"])
    i = int(tp / H)
    print(
        "pin: eye off by m",
        np.round(np.array(Z["eye"]) - e[i], 3),
        "turn by deg",
        round(float(2 * np.degrees(np.arccos(min(1, abs(q[i] @ qz))))), 2),
    )
    e = e * (1 - k) + np.array(Z["eye"]) * k
    qz = qz * np.where((q @ qz) < 0, -1, 1)[:, None]
    q = q * (1 - k) + qz * k
    q /= np.linalg.norm(q, axis=1)[:, None]
bones = [f for f in W if "bone" in f]
bt = np.array([f["t"] for f in bones])
ft = np.floor(n + 0.12)
st = [round(float(t[i]), 3) for i in np.flatnonzero(np.diff(ft) > 0) if g[i] > 0.25]  # moments a heel lands
json.dump(
    {
        "fps": 24,
        "steps": st,
        "frames": [
            dict(
                t=float(t[i]),
                eye=e[i].tolist(),
                q=q[i].tolist(),
                blink=round(float(bl[i]), 4),
                **({"bone": bones[int(np.argmin(abs(bt - s[i])))]["bone"]} if i % 5 == 0 else {}),
            )
            for i in range(len(t))
        ],
    },
    open(sys.argv[3], "w"),
)
print(
    "steps per second while walking",
    round(float((n[-1] - n[0]) / max((g > 0.6).sum() * H, 1e-6)), 2),
    "| fastest turn deg/s",
    round(float(np.abs(rate).max() / D)),
    "| head rise mm",
    round(float(np.ptp(e[(t > 7.2) & (t < 8.4), 1]) * 1000)),
)
for i in range(0, len(t), 60):
    print(
        round(t[i], 1),
        e[i].round(2),
        "yaw",
        round(yaw[i] / D),
        "pitch",
        round(pit[i] / D),
        "speed",
        v[i].round(2),
    )
