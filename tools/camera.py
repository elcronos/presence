"""camera.py in.jpg out.jpg : the recording camera's share of a still, matching tools/pov.cpp: halo round highlights, vignette, fine grain."""

import sys
import numpy as np
from PIL import Image, ImageFilter

a = np.asarray(Image.open(sys.argv[1]).convert("RGB")).astype(np.float32) / 255
H, W = a.shape[:2]
l = np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4)
h = np.clip(l - 0.62, 0, 1) * 2.2


def blur(x, r):
    s = 4
    pad = int(3 * r / s) + 1
    k = np.exp(-0.5 * (np.arange(-pad, pad + 1) / (r / s)) ** 2)
    k /= k.sum()
    o = []
    for c in range(3):
        q = np.asarray(Image.fromarray(x[..., c]).resize((W // s, H // s), Image.BOX))
        q = np.pad(q, pad, mode="edge")
        q = np.apply_along_axis(np.convolve, 0, q, k, "valid")
        q = np.apply_along_axis(np.convolve, 1, q, k, "valid")
        o.append(np.asarray(Image.fromarray(q.astype(np.float32)).resize((W, H), Image.BICUBIC)))
    return np.stack(o, -1)


l = l + 0.045 * blur(h, W * 0.006) + 0.030 * blur(h, W * 0.03)
l = np.clip(l, 0, 1)
a = np.where(l <= 0.0031308, l * 12.92, 1.055 * l ** (1 / 2.4) - 0.055)
g = np.random.default_rng(1).normal(0, 1, (H, W))
g = 0.6 * g + 0.4 * (np.roll(g, 1, 0) + np.roll(g, 1, 1)) / 1.41
m = a.mean(-1, keepdims=True)
c = np.random.default_rng(2).normal(0, 1, (H, W, 3))
a = a + (g[..., None] * 0.8 + c * 0.4) * (1.6 + 2.2 * (1 - np.abs(2 * m - 1))) / 255
Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8)).save(sys.argv[2], quality=93)
