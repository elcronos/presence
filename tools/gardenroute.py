"""gardenroute.py sim.json plan.json out.json : sitting and standing up come from the physics simulation; the walk outside follows a smooth path at the
speed of a relaxed stroll, at standing eye height above the floor, terrace or lawn. tools/povgaze.py then adds steps, sway, gaze and blinks.
"""

import json, sys
import numpy as np
from math import sin

W = json.load(open(sys.argv[1]))["frames"]
P = json.load(open(sys.argv[2]))
H = 1 / 120
T = P["length"]
t0 = P["stand_from_sim"]
S = [f for f in W if f["t"] <= t0]
e0 = np.array(S[-1]["eye"])


def ground(x, z):
    if z > 0:
        return 0.0
    a = (
        0.0115 * sin(0.83 * x + 0.47 * z + 1.3)
        + 0.0085 * sin(-0.61 * x + 1.21 * z + 0.4)
        + 0.0055 * sin(2.17 * x + 1.33 * z + 2.1)
    )
    k = min(1, max(0, (-3 - z) / 0.35))
    return max(-0.0175, -0.02) if z > -3 else -0.05 + a * k * k * (3 - 2 * k) + 0.012


K = np.array([k[0] for k in P["path"]])
X = np.array([[e0[0], e0[2]] if k[1] is None else k[1] for k in P["path"]])
n = len(K)
M = np.zeros_like(X)
for i in range(1, n - 1):
    d0 = (X[i] - X[i - 1]) / (K[i] - K[i - 1])
    d1 = (X[i + 1] - X[i]) / (K[i + 1] - K[i])
    M[i] = np.where(d0 * d1 > 0, 2 * d0 * d1 / (d0 + d1 + 1e-12), 0)
out = [dict(t=f["t"], eye=f["eye"], q=f["q"], **({"bone": f["bone"]} if "bone" in f else {})) for f in S]
b = [f for f in S if "bone" in f][-1]["bone"]
i0 = len(out)
for i in range(i0, int(T / H) + 2):
    t = i * H
    j = int(np.clip(np.searchsorted(K, t) - 1, 0, n - 2))
    h = K[j + 1] - K[j]
    u = np.clip((t - K[j]) / h, 0, 1)
    p = (
        (2 * u**3 - 3 * u**2 + 1) * X[j]
        + (u**3 - 2 * u**2 + u) * h * M[j]
        + (-2 * u**3 + 3 * u**2) * X[j + 1]
        + (u**3 - u**2) * h * M[j + 1]
    )
    g = ground(*p)
    a = min(1, (t - t0) / 1.0)
    out.append(
        dict(
            t=t,
            eye=[float(p[0]), float((e0[1] * (1 - a) + P["eye"] * a) + g), float(p[1])],
            q=S[-1]["q"],
            **({"bone": b} if i % 5 == 0 else {}),
        )
    )
v = [
    np.hypot(out[i + 12]["eye"][0] - out[i]["eye"][0], out[i + 12]["eye"][2] - out[i]["eye"][2]) / 0.1
    for i in range(i0, len(out) - 12)
]
print("top speed m/s", round(max(v), 2))
json.dump({"fps": 24, "frames": out}, open(sys.argv[3], "w"))
