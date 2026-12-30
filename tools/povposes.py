"""poses.py walk.json seconds plan            : key frame times, close enough in place and angle
poses.py walk.json seconds poses dir       : poses.txt for tools/pov.cpp"""

import os

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import json, os, sys
import numpy as np

W = json.load(open(sys.argv[1]))["frames"]
T = float(sys.argv[2])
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


if sys.argv[3] == "plan":
    D = float(sys.argv[4])
    An = float(sys.argv[5])
    ks = [0]
    n = int(T * 120)
    d = 0
    for i in range(1, n + 1):
        a = np.degrees(2 * np.arccos(min(1, abs(Q[i] @ Q[ks[-1]]))))
        m = np.linalg.norm(E[i] - E[ks[-1]])
        if m / D + a / An > 1:
            ks.append(i)
    if ks[-1] < n:
        ks.append(n)
    from covercheck import extra

    ks = sorted(f"{x:.4f}" for x in [t[k] for k in ks])
    ks = sorted(
        ks + [f"{x:.4f}" for x in extra(sys.argv[1], T, 78, 70, [float(x) for x in ks])[1]], key=float
    )  # and wherever a glance goes past both its neighbours
    print(",".join(ks))
    print(len(ks), file=sys.stderr)
elif (
    sys.argv[3] == "back"
):  # poses of a layer behind (pov.py keys with BACK=1), read by pov.cpp from the same directory
    import glob

    K = [json.load(open(f"{sys.argv[4]}/k{i}.json")) for i in range(len(glob.glob(sys.argv[4] + "/k*.json")))]
    open(sys.argv[4] + "/poses.txt", "w").write(
        f"{len(K)}\n"
        + "".join(" ".join(f"{x:.6f}" for x in [k["t"], *k["eye"], *np.ravel(k["R"])]) + "\n" for k in K)
    )
else:
    d = sys.argv[4]
    K = []
    i = 0
    BL = np.array([f.get("blink", 0) for f in W])
    EV = np.array(json.load(open(os.environ.get("PLAN", (ROOT + "/tools/walkplan.json"))))["ev"])
    import os

    while os.path.exists(f"{d}/k{i}.json"):
        K.append(json.load(open(f"{d}/k{i}.json")))
        i += 1
    N = int(T * 24) + 1
    S = 24
    o = [f"{len(K)} {N} {S}"]
    f = lambda a: " ".join(f"{x:.6f}" for x in np.ravel(a))
    for k in K:
        o.append(f"{k['t']} {f(k['eye'])} {f(k['R'])}")
    for i in range(N):
        s = i / 24
        ev = 2 ** float(np.interp(s, EV[:, 0], EV[:, 1]))
        bl = float(np.interp(s, t, BL))
        o.append(
            f"{s} {ev} {bl} "
            + " ".join(f(e) + " " + f(r) for e, r in (at(max(0, s + (j - 11.5) / 24 / 64)) for j in range(S)))
        )
    print("\n".join(o))
