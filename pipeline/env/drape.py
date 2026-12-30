"""Sheer curtain drawn open: folds of unequal width that lean, fade out or take over from their neighbours on the way down, and a hem that flares.
Usage: drape.py out.npz seed   (arrays: co, faces, uv; runtime coordinates about the middle of the gathered top, y up)
A cloth solver was tried first; at this weight and mesh size the sheet crumpled instead of hanging."""

import sys
import numpy as np
from scipy.interpolate import PchipInterpolator, CubicSpline

out, seed = sys.argv[1], int(sys.argv[2])
g = np.random.default_rng(seed)
NU, NV = 560, 70
H = 2.655
K = 8
W = 0.80
u = np.linspace(0, 1, NU)
v = np.linspace(0, 1, NV)
hv = np.linspace(0, 1, 5)
w = g.uniform(0.35, 1.9, K)
base = np.r_[0, np.cumsum(w) / w.sum()]  # fold boundaries at the heading
drift = np.c_[np.zeros(K + 1), np.cumsum(g.normal(0, 0.034, (K + 1, 4)), 1)]
drift[0] *= 0.6
drift[-1] *= 0.6
amp = np.c_[g.uniform(0.8, 1.1, K + 1), np.clip(1 + np.cumsum(g.normal(0, 0.24, (K + 1, 4)), 1), 0.22, 1.6)]
ph = g.uniform(0, 6.28, 6)
co = np.zeros((NU, NV, 3))
for j, y in enumerate(v):
    b = np.array([np.interp(y, hv, base[i] + drift[i]) for i in range(K + 1)])
    b = np.maximum.accumulate(b + np.arange(K + 1) * 1e-4)
    b = 0.7 * b + 0.3 * np.linspace(b[0], b[-1], K + 1)
    t = np.linspace(0, 1, K + 1)
    p = PchipInterpolator(np.linspace(0, 1, K + 1), b)(u)
    q = u * K
    a = CubicSpline(np.arange(K + 1), [CubicSpline(hv, amp[i])(y) for i in range(K + 1)])(q)
    s = np.sin(2 * np.pi * q)
    tri = s + 0.16 * np.sin(4 * np.pi * q + ph[0] + 1.4 * y) + 0.07 * np.sin(6 * np.pi * q + ph[1] - 2 * y)
    f = 0.72 + 0.28 * min(1, y * 2.5) + 0.22 * max(0, y - 0.75) / 0.25 * 0.6
    z = (
        0.044 * f * a * tri
        + 0.006 * np.sin(9 * q / K * 6.28 + ph[2] + 5 * y) * y
        + 0.010 * np.sin(2.6 * y + ph[3] + 3 * u) * y
    )
    x = (p - 0.5) * W * (1 - 0.05 * np.sin(np.pi * y) + 0.05 * y * y) - np.minimum(
        0.017, 0.15 * W * np.gradient(p, q)
    ) * a * np.sin(4 * np.pi * q) * f
    co[:, j] = np.c_[
        x, H * (1 - y) + 0.006 * np.sin(5 * u + ph[4]) * y + 0.004 * s * (y > 0.98), 0.09 * np.tanh(z / 0.09)
    ]
F = np.array(
    [
        (i * NV + j, i * NV + j + 1, (i + 1) * NV + j + 1, (i + 1) * NV + j)
        for i in range(NU - 1)
        for j in range(NV - 1)
    ]
)
np.savez_compressed(
    out,
    co=co.reshape(-1, 3),
    faces=F,
    uv=np.c_[np.repeat(u, NV) * 2.05, np.tile(v, NU) * H].astype(np.float32),
)
print(co.min((0, 1)), co.max((0, 1)))
