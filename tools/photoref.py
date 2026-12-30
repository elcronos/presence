"""Perspective crops from CC0 Poly Haven panoramas, used as real-photo references. Usage: photoref.py SRC_DIR OUT_DIR [sheet]"""

import sys, glob, os, numpy as np
from PIL import Image

Image.MAX_IMAGE_PIXELS = None


def view(im, yaw, pitch=-5, fov=74, W=960, H=540):
    h, w = im.shape[:2]
    f = W / 2 / np.tan(np.radians(fov) / 2)
    x, y = np.meshgrid(np.arange(W) - W / 2 + 0.5, H / 2 - np.arange(H) - 0.5)
    d = np.stack([x, y, np.full_like(x, f)], -1)
    d /= np.linalg.norm(d, axis=-1, keepdims=True)
    p, a = np.radians(pitch), np.radians(yaw)
    Y = d[..., 1] * np.cos(p) + d[..., 2] * np.sin(p)
    Z = d[..., 2] * np.cos(p) - d[..., 1] * np.sin(p)
    X = d[..., 0] * np.cos(a) + Z * np.sin(a)
    Z = Z * np.cos(a) - d[..., 0] * np.sin(a)
    u = (np.arctan2(X, Z) / (2 * np.pi) + 0.5) * w - 0.5
    v = (0.5 - np.arcsin(np.clip(Y, -1, 1)) / np.pi) * h - 0.5
    u0, v0 = np.floor(u).astype(int), np.clip(np.floor(v).astype(int), 0, h - 2)
    fu, fv = (u - np.floor(u))[..., None], np.clip(v - v0, 0, 1)[..., None]
    a_, b_, c_, d_ = im[v0, u0 % w], im[v0, (u0 + 1) % w], im[v0 + 1, u0 % w], im[v0 + 1, (u0 + 1) % w]
    return ((a_ * (1 - fu) + b_ * fu) * (1 - fv) + (c_ * (1 - fu) + d_ * fu) * fv + 0.5).astype("u1")


if __name__ == "__main__":
    src, out = sys.argv[1:3]
    os.makedirs(out, exist_ok=True)
    for f in sorted(glob.glob(src + "/*.jpg")):
        im = Image.open(f).convert("RGB")
        im = np.asarray(im.resize((8192, 4096), Image.LANCZOS) if im.width > 8192 else im)
        n = os.path.basename(f)[:-4]
        for y in range(0, 360, 60):
            Image.fromarray(view(im, y)).save(f"{out}/{n}_{y:03d}.jpg", quality=93)
