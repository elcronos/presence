"""covercheck.py view.json seconds keyfov outfov t0,t1,... : is every part of every frame inside a neighbouring key picture?
Prints the frames whose edges no key covers and the extra key times that cover them. The room is far compared with the steps between keys, so
turning decides; points are placed 3 m away to include a little parallax."""

import json, sys
import numpy as np


def extra(view, T, KF, OF, K, near=2.2):
    """(frames with an uncovered edge, key times to add)"""
    W = json.load(open(view))["frames"]
    K = sorted(K)
    E = np.array([f["eye"] for f in W])
    Q = np.array([f["q"] for f in W])
    t = np.array([f["t"] for f in W])

    def R(q):
        x, y, z, w = q / np.linalg.norm(q)
        return np.array(
            [
                [1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)],
                [2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)],
                [2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)],
            ]
        )

    def at(s):
        i = int(np.clip(np.searchsorted(t, s) - 1, 0, len(t) - 2))
        u = np.clip((s - t[i]) / (t[i + 1] - t[i]), 0, 1)
        q = Q[i + 1] if Q[i] @ Q[i + 1] > 0 else -Q[i + 1]
        return E[i] * (1 - u) + E[i + 1] * u, R(Q[i] * (1 - u) + q * u)

    tk, to = np.tan(np.radians(KF / 2)), np.tan(np.radians(OF / 2))
    g = np.linspace(-1, 1, 17)
    X, Y = np.meshgrid(g, g)
    D = np.stack([X * to, Y * to * 9 / 16, -np.ones_like(X)], -1).reshape(-1, 3)

    def miss(s, K):
        e, r = at(s)
        p = e + (D @ r.T) * 3
        ok = np.zeros(len(p), bool)
        for k in K:
            if abs(k - s) > near:
                continue
            ek, rk = at(k)
            c = (p - ek) @ rk
            ok |= (
                (c[:, 2] < 0)
                & (np.abs(c[:, 0] / -c[:, 2]) <= tk)
                & (np.abs(c[:, 1] / -c[:, 2]) <= tk * 9 / 16)
            )
        return 1 - ok.mean()

    F = np.arange(int(T * 24) + 1) / 24
    bad = [(round(float(s), 2), round(float(m), 3)) for s in F for m in [miss(s, K)] if m > 0.002]
    add = []
    while True:
        m, s = max((miss(s, K), s) for s in F)
        if m <= 0.002:
            return bad, add
        add.append(float(s))
        K = sorted(K + [float(s)])


if __name__ == "__main__":
    a = sys.argv
    bad, add = extra(a[1], *map(float, a[2:5]), list(map(float, a[5].split(","))))
    print("uncovered frames", bad)
    print("EXTRA", ",".join(f"{x:.4f}" for x in add))
