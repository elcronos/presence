"""Cameras for the living room capture: python roomcams.py out.json [n_train]. Held-out views come first."""

import json, sys, random, math

n = int(sys.argv[2]) if len(sys.argv) > 2 else 110
r = random.Random(5)
U = r.uniform
C = []
W, H = 640, 360
hf = lambda f: math.degrees(
    2 * math.atan(math.tan(math.radians(f) / 2) * H / W)
)  # horizontal to vertical field of view


def add(s, c, p, t, f):
    C.append(dict(name=f"{s}_{len(C):03d}", split=s, cat=c, pos=list(p), target=list(t), fovy=f, w=W, h=H))


for c, p, t, f in (
    ("hero", (2.6, 1.35, 1.35), (-1.5, 0.72, 4.3), 58),
    ("hero", (-3.9, 1.25, 2.0), (-0.3, 0.62, 4.3), 54),
    ("closeup", (0.55, 1.02, 2.55), (-0.75, 0.46, 4.1), 44),
    ("standing", (0.4, 1.6, 1.2), (-3.2, 0.8, 4.6), 62),
    ("standing", (-1.8, 1.6, 1.0), (0.4, 0.6, 4.6), 62),
    ("seated", (-3.4, 1.15, 3.0), (0, 0.6, 3.8), 60),
    ("table", (-2.2, 1.1, 2.0), (-0.8, 0.4, 3.2), 50),
    ("garden", (-1.0, 1.6, 5.6), (-1.6, 1.0, -3.0), 66),
):
    add("test", c, p, t, hf(f))
for i in range(n):
    u = (i + 0.5) / n
    if u < 0.30:
        a = U(-0.2, 1.0)
        p = (2.6 + U(-1.6, 1.0), U(1.0, 1.75), 1.35 + U(-0.8, 1.3))
        t = (U(-2.8, -0.6), U(0.4, 1.1), U(3.4, 4.8))  # around the first still
    elif u < 0.58:
        p = (-3.9 + U(-0.8, 1.6), U(0.9, 1.7), 2.0 + U(-1.2, 1.2))
        t = (U(-1.2, 1.4), U(0.4, 1.0), U(3.4, 5.0))  # around the second
    elif u < 0.76:
        p = (U(-2.4, 1.4), U(0.7, 1.5), U(1.7, 3.0))
        t = (U(-2.0, 0.2), U(0.35, 0.6), U(3.0, 4.4))
        p = (p[0], p[1], min(p[2], 2.4) if -1.8 < p[0] < -0.2 else p[2])  # near the sofa and table
    elif u < 0.90:
        p = (U(-4.4, 3.4), U(1.2, 2.0), U(0.5, 1.6))
        t = (p[0] * 0.6 + U(-1.5, 1.5), U(0.6, 1.7), 6.0)  # walls and kitchen behind
    else:
        p = (U(-3.5, 1.0), U(1.2, 1.8), U(5.1, 6.0))
        t = (U(-3, 0.5), U(0.6, 1.3), U(-3, 0))  # towards the garden
    add("train", "", p, t, hf(U(56, 74)))
json.dump(C, open(sys.argv[1], "w"), indent=0)
