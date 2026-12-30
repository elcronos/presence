"""eye.py linear.npy out.jpg ev [strength] : from traced light to what a person sees. Same steps as tools/pov.cpp:
veiling glare, exposure, local adaptation (the bright garden and the dim room each settle partly to their own level, edges kept), softer far edge, view transform, grain.
"""

import os

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import sys, math
import numpy as np
from PIL import Image

a = np.load(sys.argv[1]).astype(np.float32)[..., :3]
H, W = a.shape[:2]
ev = float(sys.argv[3])
K = float(sys.argv[4]) if len(sys.argv) > 4 else 0.08
WB = 0.30
KH = 0.24
KT = 1.1
WS = -0.20
KS = 0.20
if os.environ.get("EYE"):
    exec(os.environ["EYE"])  # e.g. EYE='WB=.1;KH=.1' to compare finishes on stored renders


def rs(x, w, h, m=Image.BOX):
    return np.asarray(Image.fromarray(x.astype(np.float32)).resize((w, h), m))


def g1(x, r):
    n = int(3 * r) + 1
    k = np.exp(-0.5 * (np.arange(-n, n + 1) / r) ** 2)
    k /= k.sum()
    q = np.pad(x, n, mode="edge")
    q = np.apply_along_axis(np.convolve, 0, q, k, "valid")
    return np.apply_along_axis(np.convolve, 1, q, k, "valid")


def up(x):
    return rs(x, W, H, Image.BICUBIC)


def glare(c):
    w, h = W // 8, H // 8
    q = np.minimum(c, 60)
    o = []
    for i in range(3):
        s = rs(q[..., i], w, h)
        o.append(up(0.55 * g1(s, max(0.7, w * 0.003)) + 0.10 * g1(s, w * 0.018) + 0.35 * g1(s, w * 0.05)))
    return np.maximum(np.stack(o, -1), 0)


a = a * 2**ev
GL = float(os.environ.get("GLARE", ".022"))
a = a * (1 - GL) + glare(a) * GL
q = np.log(np.clip(a[::4, ::4], 2e-3, 4)).reshape(-1, 3).mean(0)
wb = (
    (q[2] - q[0]) / 2 * WB * min(1, max(0, (ev + 1.25) / 0.5))
)  # the eye settles part of the way to the warmth of the light around it; outdoors the sun is already the reference
Y = np.log2(np.maximum(a @ np.array([0.2126, 0.7152, 0.0722], np.float32), 1e-4))
w, h = W // 4, H // 4
y = np.clip(rs(Y, w, h), -9, 5)
r = w * 0.045  # guided filter: smooth inside surfaces, sharp at the window frame
m = g1(y, r)
v = g1(y * y, r) - m * m
A = v / (v + 0.35)
B = m - A * m
base = up(g1(A, r)) * np.clip(Y, -9, 5) + up(g1(B, r))
mid = -3.4  # log2 of the level the view transform shows as middle grey, with the clip's exposure
over = base - mid
gain = -K * over - KH * np.maximum(over - KT, 0)
gain = np.clip(gain, -1.6, 0.35) + KS * np.clip(-over - 1.2, 0, 3)
a = a * (2**gain)[..., None]
lit = np.clip((over - 0.6) / 2.2, 0, 1)
lit = lit * lit * (3 - 2 * lit)
day = min(1, max(0, (ev + 1.25) / 0.5))
ww = wb * (1 - lit) - WS * lit * day
a = a * np.exp(np.stack([ww, 0 * ww, -ww], -1)).astype(
    np.float32
)  # what the sun reaches keeps the warmth of the sun
wm = float(os.environ.get("WARM", ".06"))
wm = wm * (1 - day) + day * (0.2 * wm + 0.8 * wm * lit)
wr, wbl = np.exp(wm), np.exp(-wm)
a = a * (np.stack([wr, 0 * wr + 1, wbl], -1) / (0.2126 * wr + 0.7152 + 0.0722 * wbl)[..., None]).astype(
    np.float32
)  # late sun: warm outdoors and where the garden shows, close to neutral in the room
CS = float(os.environ.get("SHADE", ".7"))
sh = 1 - np.clip((over - 1.6) / 1.6, 0, 1)
cs = CS * sh * np.clip((a[..., 2] / np.maximum(a[..., 1], 1e-6) - 0.85) / 0.2, 0, 1)
a[..., 0] += cs * np.maximum(
    np.minimum(a[..., 1], a[..., 2]) - a[..., 0], 0
)  # neutral surfaces in open shade keep only part of the sky's blue; leaves and the sky itself are left alone
a[..., 2] -= (0.78 + 0.17 * sh) * np.maximum(
    a[..., 2] - np.maximum(a[..., 0], a[..., 1]), 0
)  # cameras hold back the blue of open shade
yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
d = np.hypot((xx / W - 0.5) * 2, (yy / H - 0.5) * 2 * H / W)
soft = np.stack([up(g1(rs(a[..., i], W // 2, H // 2), max(0.6, W / 2600))) for i in range(3)], -1)
t = np.clip((d - 0.62) / 0.5, 0, 1)[..., None] * 0.75
a = np.maximum(a * (1 - t) + soft * t, 0)
a *= (1 - 0.10 * (d * d))[..., None]
L = np.fromfile((ROOT + "/film/data/lut4750.rgb"), np.uint16).reshape(65, 65, 65, 3).astype(np.float32)
p = np.clip((np.log2(np.maximum(a, 1e-6)) + 12) / 20 * 64, 0, 63.999)
i = p.astype(int)
f = p - i
o = np.zeros_like(a)
for k in range(8):
    b = [k >> c & 1 for c in range(3)]
    wt = np.prod([f[..., c] if b[c] else 1 - f[..., c] for c in range(3)], 0)
    o += L[i[..., 2] + b[2], i[..., 1] + b[1], i[..., 0] + b[0]] * wt[..., None]
o /= 65535
CX = [0, 0.06, 0.14, 0.25, 0.5, 0.75, 0.9, 1.0]
CY = [
    0,
    0.040,
    0.118,
    0.250,
    0.565,
    0.838,
    0.948,
    1.0,
]  # the finish of a phone or compact camera: true blacks, brighter middle, light edge sharpening; same table in tools/pov.cpp


def fin(o):
    from scipy.interpolate import PchipInterpolator as Q

    o = Q(CX, CY)(np.clip(o, 0, 1)).astype(np.float32)
    y = o @ np.array([0.2126, 0.7152, 0.0722], np.float32)
    d = np.clip(y - g1(y, max(0.55, 1.1 * W / 1600)), -0.10, 0.10) * 0.45
    return y[..., None] + (o - y[..., None]) * 1.05 + d[..., None]


o = fin(o)
g = np.random.default_rng(1).normal(0, 1, (H, W)).astype(np.float32)
g = 0.6 * g + 0.28 * (np.roll(g, 1, 0) + np.roll(g, 1, 1))
c = np.random.default_rng(2).normal(0, 1, (H, W, 3))
l = np.minimum(o.mean(-1, keepdims=True), 1)
o = o + (g[..., None] * 0.8 + c * 0.35) * (1.2 + 2.6 * (1 - l) ** 1.5) / 255
Image.fromarray((np.clip(o, 0, 1) * 255 + 0.5).astype(np.uint8)).save(sys.argv[2], quality=94)
print("eye", sys.argv[2], "gain", gain.min().round(2), gain.max().round(2))
