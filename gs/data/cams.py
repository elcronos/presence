"""Camera list for the doorway capture volume: python cams.py standin|env out.json [n_train]"""

import json, sys, random, math

mode, out = sys.argv[1:3]
n = int(sys.argv[3]) if len(sys.argv) > 3 else 120
random.seed(11)
W, H = 512, 384
C = []


def add(split, cat, pos, tgt, fovy=60, up=(0, 1, 0)):
    C.append(
        dict(
            name=f"{split}_{len(C):03d}",
            split=split,
            cat=cat,
            pos=list(pos),
            target=list(tgt),
            fovy=fovy,
            w=W,
            h=H,
            up=list(up),
        )
    )


hx = 1.2 if mode == "standin" else 2.9  # half opening
plant = (1.75, 0.75, 1.0) if mode == "standin" else (-3.3, 1.6, -5.2)
U = random.uniform
# held-out first, so that they always exist
T = lambda *a, **k: add("test", *a, **k)
T("seated", (-1.0, 1.17, 3.9), (0.1, 0.7, -0.6))
T("seated", (0.6, 1.17, 3.6), (-0.2, 0.8, -1))
T("seated", (-1.45, 1.17, 3.4), (1.2, 0.5, 0.6))
T("standing", (0, 1.66, 3.3), (0.2, 0.4, -0.8))
T("standing", (-1.6, 1.66, 2.2), (1.3, 0.5, 0.3))
T("standing", (1.0, 1.66, 2.9), (-0.6, 0.3, -0.4))
T("lateral", (-2.4, 1.5, 1.6), (0.6, 0.5, 0.1))
T("lateral", (2.5, 1.3, 2.4), (-0.8, 0.5, -0.4))
T("lateral", (-0.3, 1.5, 1.4), (-1.6, 0.9, -0.2))
T("closeup", (0.3, 0.32, 1.1), (0.05, 0, 0.55))
T(
    "closeup",
    (1.15, 0.9, 1.35) if mode == "standin" else (0.7, 0.4, 1.5),
    plant if mode == "standin" else (1.0, 0, 1.0),
)
T("closeup", (0.4, 0.3, -1.6), (0.2, -0.03, -2.35) if mode == "standin" else (0.2, -0.03, -3.2))
T("unusual", (0.2, 0.22, 2.4), (0.3, 0.3, -0.5))
T("unusual", (0, 2.5, 1.8), (0.1, 0, 0.5), up=(0, 0, -1))
T("unusual", (-1.2, 1.2, 2.6), (0.5, 0.7, 0), up=(0.5, 0.87, 0))
T("doorway", (0, 1.6, 0.15), (0.2, 0.2, -2.6))
T("doorway", (0.3, 1.5, -1.5), (-0.2, 0.4, 1.5))
T("doorway", (-0.8, 1.3, -0.6), (1.5, 0.4, 1.4))
for i in range(n):
    u = i / n
    if u < 0.42:
        p = (U(-2.6, 2.6), U(0.35, 2.2), U(1.0, 4.4))
        t = (U(-hx, hx), U(0, 1.4), U(-1.5, 1.2))  # room looking at doorway
    elif u < 0.58:
        p = (U(-2.2, 2.2), U(0.25, 0.8), U(0.6, 3))
        t = (p[0] + U(-0.6, 0.6), 0, p[2] - U(0.3, 1))  # floor, close
    elif u < 0.72:
        a = U(0, 6.28)
        d = U(0.6, 1.3)
        p = (
            (min(2.9, plant[0] + d * math.cos(a)), U(0.35, 1.6), max(0.2, plant[2] + d * math.sin(a)))
            if mode == "standin"
            else (U(-2.5, 1), U(0.6, 1.8), U(-4, -2))
        )
        t = tuple(q + U(-0.15, 0.15) for q in plant)
    elif u < 0.88:
        p = (U(-hx + 0.25, hx - 0.25), U(0.3, 1.9), U(-1.8, 0.3))
        t = (U(-1.6, 1.6), U(-0.05, 0.3), U(-3.4, -1.8))  # terrace and lawn
    else:
        p = (U(-1.6, 1.6), U(0.6, 1.8), U(-2.2, -0.7))
        t = (U(-1, 1.6), U(0.1, 1.2), U(0.2, 3))  # looking back in
    add("train", "", p, t, U(48, 68))
json.dump(C, open(out, "w"), indent=0)
