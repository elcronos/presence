#!/usr/bin/env python3
"""Close-ups of the hands (front, side, top) against the thing they hold. Output: sim/build/hands.png"""

import json, os, subprocess, sys
from PIL import Image, ImageDraw

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from stick import D, OUT, I, BONES


def rot(q, v):
    x, y, z, w = q
    t = [2 * (y * v[2] - z * v[1]), 2 * (z * v[0] - x * v[2]), 2 * (x * v[1] - y * v[0])]
    return [
        v[0] + w * t[0] + y * t[2] - z * t[1],
        v[1] + w * t[1] + z * t[0] - x * t[2],
        v[2] + w * t[2] + x * t[1] - y * t[0],
    ]


CASES = [
    ("thighs", ["0:0:0:-.6"], 0.5, "l"),
    ("door", ["c"], 29.0, "r"),
    ("mug", ["0:64:0:-.1", ".1:0:0:-.1", "4.0:0:-.45:-.95", "5.5:32:-.45:-.95", "5.7:0:-.45:-.95"], 9.0, "r"),
    (
        "mughold",
        ["0:64:0:-.1", ".1:0:0:-.1", "4.0:0:-.45:-.95", "5.5:32:-.45:-.95", "5.7:0:-.45:-.95"],
        11.5,
        "r",
    ),
    ("watch", ["c"], 13.0, "l"),
    ("show", ["c"], 8.0, "r"),
    ("leaf", ["c"], 50.0, "r"),
]
W, S = 360, 1000
im = Image.new("RGB", (W * 3, W * len(CASES)), "white")
for r, (name, sc, t, s) in enumerate(CASES):
    d = json.loads(
        subprocess.run(
            [D, "run", str(max(1, int(t * 120) - 1)), str(t)] + sc, capture_output=True, text=True
        ).stdout.splitlines()[-1]
    )
    J = d["J"]
    H = J[I["middle_01_" + s]][:3]
    for c, (ax, ay, sy, lab) in enumerate(
        [(0, 1, -1, "front (from room)"), (2, 1, -1, "side (from +x)"), (0, 2, 1, "top")]
    ):
        p = Image.new("RGB", (W, W), "white")
        g = ImageDraw.Draw(p)
        T = lambda q: (W / 2 + (q[ax] - H[ax]) * S, W / 2 + sy * (q[ay] - H[ay]) * S)

        def seg(a, b, w, col):
            g.line([T(a), T(b)], fill=col, width=max(1, int(w * S)))

        if name == "door":
            seg([-2.97 + d["door"], 0.9, -0.02], [-2.97 + d["door"], 1.2, -0.02], 0.022, (120, 210, 220))
        if name == "thighs":
            seg(J[I["thigh_" + s]][:3], J[I["calf_" + s]][:3], 0.15, (225, 215, 200))
        if name.startswith("mug"):
            q = d["mugq"]
            b = d["mug"]
            P = lambda v: [m + n for m, n in zip(rot(q, v), b)]
            seg(P([0, 0, 0]), P([0, 0.095, 0]), 0.082, (215, 235, 215))
            pts = [
                [0.041, 0.075, 0],
                [0.066, 0.072, 0],
                [0.071, 0.048, 0],
                [0.066, 0.022, 0],
                [0.041, 0.02, 0],
            ]
            for a, e in zip(pts, pts[1:]):
                seg(P(a), P(e), 0.010, (120, 180, 120))
        for a, b, w in BONES:
            if not (
                b.endswith("_" + s)
                and (a.startswith(("hand", "lowerarm", "thumb", "index", "middle", "ring", "pinky")))
            ):
                continue
            col = (200, 60, 40) if "thumb" in b else ((40, 90, 210) if "index" in b else (90, 90, 100))
            seg(J[I[a]][:3], J[I[b]][:3], 0.016 if "_0" in a else 0.008, col)
        for f, col in (
            ("thumb", (200, 60, 40)),
            ("index", (40, 90, 210)),
            ("middle", (90, 90, 100)),
            ("ring", (90, 90, 100)),
            ("pinky", (150, 90, 160)),
        ):
            q = J[I[f + "_03_" + s]]
            seg(q[:3], q[3:], 0.014, col)
        if s == "l":
            q = J[I["watch_m"]]
            seg(q[:3], q[3:], 0.003, (0, 0, 0))
        g.text((4, 4), f"{name} {s} {lab} t{d['t']:.1f} a{d['act']}", fill=(0, 0, 0))
        im.paste(p, (c * W, r * W))
im.save(os.path.join(OUT, "hands.png"))
