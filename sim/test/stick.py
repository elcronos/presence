#!/usr/bin/env python3
"""Stick-figure contact sheets of simulated sequences: python3 stick.py [sequence...]; PNGs go to sim/build/."""

import json, os, subprocess, sys, math
from PIL import Image, ImageDraw

H = os.path.dirname(os.path.abspath(__file__))
D = os.path.join(H, "../build/dump")
OUT = os.path.join(H, "../build")
names = [
    l.strip()[2:].split("=")[0] for l in open(os.path.join(H, "../src/bones_gen.h")) if l.startswith("  B_")
]
I = {n: i for i, n in enumerate(names)}
SEQ = {  # every, seconds, script, frame range, views
    "stand": (18, 4.2, ["0:0:0:-.1", ".5:64:0:-.1", ".6:0:0:-.1"], (2, 28), "side"),
    "sit": (
        18,
        9.6,
        ["0:0:0:-.1", ".3:64:0:-.1", ".4:0:0:-.1", "4.5:64:0:-.2", "4.6:0:0:-.2"],
        (30, 64),
        "side",
    ),
    "walk": (
        8,
        9,
        ["0:0:1.57:-.1", ".3:64:1.57:-.1", ".4:0:1.57:-.1", "4.6:1:1.57:-.1", "7.2:0:1.57:-.1"],
        (68, 110),
        "walk",
    ),
    "door": (30, 34.6, ["c"], (78, 137), "both"),
    "cine": (150, 60, ["c"], (0, 48), "both"),
    "hands": (60, 15, ["c"], (3, 30), "both"),
    "tree": (60, 60, ["c"], (76, 120), "both"),
}
BONES = [
    ("pelvis", "spine_01", 9),
    ("spine_01", "spine_02", 9),
    ("spine_02", "spine_03", 10),
    ("spine_03", "neck_01", 10),
    ("neck_01", "head", 5),
]
for s in "lr":
    BONES += [
        ("spine_03", "clavicle_" + s, 2),
        ("clavicle_" + s, "upperarm_" + s, 5),
        ("upperarm_" + s, "lowerarm_" + s, 5),
        ("lowerarm_" + s, "hand_" + s, 4),
        ("pelvis", "thigh_" + s, 6),
        ("thigh_" + s, "calf_" + s, 8),
        ("calf_" + s, "foot_" + s, 6),
        ("foot_" + s, "ball_" + s, 4),
    ]
    for f in ("thumb", "index", "middle", "ring", "pinky"):
        BONES += [
            ("hand_" + s, f + "_01_" + s, 1),
            (f + "_01_" + s, f + "_02_" + s, 1),
            (f + "_02_" + s, f + "_03_" + s, 1),
        ]


def proj(view, com):
    if view == "front":
        return lambda p: (p[0] - com[0], p[1])  # seen from the room looking at the garden
    if view == "top":
        return lambda p: (p[0] - com[0], -(p[2] - com[2]) + 1)
    if view == "sidex":
        return lambda p: (p[0] - com[0], p[1])
    return lambda p: (p[2] - com[2], p[1])  # seen from +x, garden to the left


def panel(d, view, W, HH, S):
    im = Image.new("RGB", (W, HH), "white")
    g = ImageDraw.Draw(im)
    com = d["com"]
    f = proj(view, com)
    T = lambda p: (W / 2 + f(p)[0] * S, HH - 28 - f(p)[1] * S)
    J = d["J"]
    J3 = lambda n: J[I[n]][:3]

    def box(a, b, c):
        p, q = T(a), T(b)
        g.rectangle([min(p[0], q[0]), min(p[1], q[1]), max(p[0], q[0]), max(p[1], q[1])], outline=c)

    if view != "top":
        box((-2.3, 0, 3.85), (0.3, 0.43, 4.8), (190, 150, 110))
        box((-2.3, 0, 4.55), (0.3, 0.82, 4.8), (190, 150, 110))
        box((-1.65, 0, 2.6), (-0.35, 0.36, 3.3), (120, 170, 120))
    g.line([(0, HH - 28), (W, HH - 28)], fill=(200, 200, 200))
    s = d["door"]
    hp = (-2.97 + s, 0.9, -0.02)
    ht = (-2.97 + s, 1.2, -0.02)
    g.line([T(hp), T(ht)], fill=(0, 150, 160), width=3)
    order = sorted(
        BONES,
        key=lambda b: (b[0].endswith("_l") or b[1].endswith("_l")) if view != "front" else 0,
        reverse=True,
    )
    for a, b, w in order:
        c = (60, 60, 70)
        if (a + b).count("_r") and not b.startswith("neck"):
            c = (200, 60, 40)
        if a.endswith("_l") or b.endswith("_l"):
            c = (40, 90, 210)
        g.line([T(J3(a)), T(J3(b))], fill=c, width=max(1, int(w * S / 150)))
    for n in names:
        if "_03_" in n or n.startswith("ball"):
            g.line(
                [T(J[I[n]][:3]), T(J[I[n]][3:])],
                fill=(40, 90, 210) if n.endswith("_l") else (200, 60, 40),
                width=1 if "_03_" in n else 3,
            )
    h = T([(a + b) / 2 for a, b in zip(J[I["head"]][:3], J[I["head"]][3:])])
    r = 0.10 * S
    g.ellipse([h[0] - r * 0.8, h[1] - r, h[0] + r * 0.8, h[1] + r], outline=(60, 60, 70), width=2)
    e = T(d["eye"])
    g.ellipse([e[0] - 2, e[1] - 2, e[0] + 2, e[1] + 2], fill=(0, 0, 0))
    c = T(d["com"])
    g.ellipse([c[0] - 4, c[1] - 4, c[0] + 4, c[1] + 4], outline=(220, 160, 0), width=2)
    g.line([c, (c[0], HH - 28)], fill=(240, 200, 90))
    m = T([d["mug"][0], d["mug"][1] + 0.047, d["mug"][2]])
    g.ellipse([m[0] - 4, m[1] - 6, m[0] + 4, m[1] + 6], outline=(0, 120, 0))
    g.text((4, 3), f"{d['t']:.2f}s m{d['mode']} p{d['phase']} a{d['act']}", fill=(0, 0, 0))
    g.text(
        (4, 14),
        f"seat {d['seat']:.0f} leg {d['leg']:.0f} {'L' if d['feet'][0] else '-'}{'R' if d['feet'][1] else '-'} s{d['door']:.2f}",
        fill=(90, 90, 90),
    )
    return im


def main():
    for q in sys.argv[1:] or ["stand", "sit", "walk", "door"]:
        ev, T, sc, (a, b), v = SEQ[q]
        rows = [
            json.loads(l)
            for l in subprocess.run(
                [D, "run", str(ev), str(T)] + sc, capture_output=True, text=True
            ).stdout.splitlines()
        ]
        rows = rows[a:b]
        views = {"side": ["side"], "walk": ["sidex"], "both": ["side", "front"]}[v]
        W, HH, S = 200, 330, 150
        step = max(1, math.ceil(len(rows) * len(views) / 36))
        rows = rows[::step]
        P = [panel(r, w, W, HH, S) for r in rows for w in views]
        cols = 9 if len(views) == 1 else 8
        R = math.ceil(len(P) / cols)
        im = Image.new("RGB", (cols * W, R * HH), "white")
        for i, p in enumerate(P):
            im.paste(p, (i % cols * W, i // cols * HH))
        f = os.path.join(OUT, f"stick_{q}.png")
        im.save(f)
        print(f, im.size)


if __name__ == "__main__":
    main()
