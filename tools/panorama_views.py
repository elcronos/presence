"""Ordinary camera views cut from HDR panoramas and given the film's finish. Usage: panorama_views.py name.hdr outdir u,pitch,fov,ev ..."""

import bpy, numpy as np, sys, subprocess, math, os

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
src, out = sys.argv[1:3]
k = os.path.basename(src).split(".")[0]
im = bpy.data.images.load(os.path.abspath(src))
W, H = im.size
a = np.empty(W * H * 4, np.float32)
im.pixels.foreach_get(a)
a = a.reshape(H, W, 4)[::-1, :, :3]
for n, v in enumerate(sys.argv[3:]):
    u, p, fov, ev = map(float, v.split(","))
    w, h = 1600, 900
    f = w / 2 / math.tan(math.radians(fov / 2))
    y, x = np.mgrid[0:h, 0:w]
    X = (x + 0.5 - w / 2) / f
    Y = -(y + 0.5 - h / 2) / f
    Z = np.ones_like(X)
    c, s = math.cos(math.radians(p)), math.sin(math.radians(p))
    Y, Z = Y * c + Z * s, Z * c - Y * s
    r = np.sqrt(X * X + Y * Y + Z * Z)
    U = ((np.arctan2(X, Z) / (2 * np.pi) + u) % 1) * W - 0.5
    V = (0.5 - np.arcsin(Y / r) / np.pi) * H - 0.5
    i = np.floor(U).astype(int)
    j = np.floor(V).astype(int)
    fu, fv = (U - i)[..., None], (V - j)[..., None]
    g = lambda i, j: a[np.clip(j, 0, H - 1), i % W]
    o = (g(i, j) * (1 - fu) + g(i + 1, j) * fu) * (1 - fv) + (
        g(i, j + 1) * (1 - fu) + g(i + 1, j + 1) * fu
    ) * fv
    q = np.exp(np.log(o @ np.array([0.2126, 0.7152, 0.0722]) + 1e-4).mean())
    o *= 0.16 / q * np.array([1.22, 1.0, 0.70])
    np.save(f"{out}/{k}_{n}.npy", o.astype(np.float16))
    subprocess.run(
        [sys.executable, ROOT + "/tools/eye.py", f"{out}/{k}_{n}.npy", f"{out}/{k}_{n}.jpg", str(ev - 1.1)]
    )
