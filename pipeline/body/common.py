"""Shared loaders for the body pipeline. Reads CC0 MakeHuman/MPFB asset data only.
Frame: runtime (metres, +Y up, facing -Z, character left = -X)."""

import os

os.environ.setdefault("OMP_NUM_THREADS", "2")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "2")
import numpy as np, json, gzip, pickle

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
# MakeHuman data is not part of this repository: clone github.com/makehumancommunity/mpfb2 and unpack the MakeHuman system assets, then point these at them
MP = os.environ.get("MPFB", ROOT + "/build/mpfb2") + "/src/mpfb/data/"
MH = os.environ.get("MAKEHUMAN", ROOT + "/build/makehuman") + "/"
W = ROOT + "/build/body/"
os.makedirs(W, exist_ok=True)
OUT = ROOT + "/web/assets/"
DOC = ROOT + "/docs/body/"
FLIP = np.array([-1.0, 1.0, -1.0])


def load_obj(path):
    v = []
    vt = []
    fv = []
    ft = []
    fg = []
    g = None
    for l in open(path):
        s = l.split()
        if not s:
            continue
        if s[0] == "v":
            v.append([float(x) for x in s[1:4]])
        elif s[0] == "vt":
            vt.append([float(x) for x in s[1:3]])
        elif s[0] == "g":
            g = s[1] if len(s) > 1 else ""
        elif s[0] == "f":
            a = [x.split("/") for x in s[1:]]
            fv.append([int(x[0]) - 1 for x in a])
            ft.append([int(x[1]) - 1 if len(x) > 1 and x[1] else 0 for x in a])
            fg.append(g)
    return np.array(v), np.array(vt) if vt else np.zeros((1, 2)), fv, ft, fg


def target(name, n):
    d = np.zeros((n, 3))
    for l in gzip.open(MP + "targets/" + name + ".target.gz", "rt"):
        s = l.split()
        if len(s) == 4 and s[0][0] != "#":
            d[int(s[0])] = [float(x) for x in s[1:]]
    return d


# adult male, about 35 y, average weight, slightly above average muscle
MUSCLE = 0.42
HEIGHT = 0.10
OLD = 0.16
WEIGHT = 0.50


def shaped():
    v, vt, fv, ft, fg = load_obj(MP + "3dobjs/base.obj")
    n = len(v)
    v = (
        v
        + (1 - OLD) * target("macrodetails/caucasian-male-young", n)
        + OLD * target("macrodetails/caucasian-male-old", n)
    )
    for m, wm in (("averagemuscle", 1 - MUSCLE), ("maxmuscle", MUSCLE)):
        for a, wa in (("young", 1 - OLD), ("old", OLD)):
            for w, ww in (("averageweight", 1 - WEIGHT), ("maxweight", WEIGHT)):
                k = wm * wa * ww
                v += k * target(f"macrodetails/universal-male-{a}-{m}-{w}", n)
                v += k * HEIGHT * target(f"macrodetails/height/male-{a}-{m}-{w}-maxheight", n)
                v += k * 0.35 * target(f"macrodetails/proportions/male-{a}-{m}-{w}-idealproportions", n)
    return v, vt, fv, ft, fg


def groups(fv, fg):
    g = {}
    for f, n in zip(fv, fg):
        g.setdefault(n, set()).update(f)
    return {k: np.array(sorted(s)) for k, s in g.items()}
