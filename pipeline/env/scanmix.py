"""Maps made from scans (Poly Haven, CC0): a jointless slab of pitted limestone, a painted outside wall, and straightened photographs of narrow leaves.
Usage: scanmix.py   (writes build/tex/slab_*, wall_*, leaf_photo.png)"""

import os, json, io, urllib.request
import numpy as np
from PIL import Image

Image.MAX_IMAGE_PIXELS = None
ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
S = ROOT + "/build/scans/"
T = ROOT + "/build/tex/"
rd = lambda p, m="RGB": np.asarray(Image.open(p).convert(m)).astype(np.float32) / 255
lin = lambda a: np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4)
enc = lambda a: np.where(a <= 0.0031308, a * 12.92, 1.055 * np.clip(a, 0, None) ** (1 / 2.4) - 0.055)
av = (
    lambda a: a.reshape(-1, a.shape[-1]).mean(0, dtype=np.float64).astype(np.float32)
)  # float32 sums over millions of pixels drift


def put(n, a):
    Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8)).save(T + n + ".png")
    print(n, a.shape, av(a).round(3), flush=True)


def low(a, k):
    s = Image.fromarray
    h, w = a.shape[:2]
    f = lambda c: np.asarray(s(c).resize((w // k, h // k), Image.BOX).resize((w, h), Image.BICUBIC))
    return np.stack([f(a[..., i]) for i in range(a.shape[2])], -1) if a.ndim == 3 else f(a)


def slab(n=4096):
    """One stone without joints: pieces of the scan's own tiles laid over each other with torn, soft edges, their overall tone evened out."""
    c = lin(rd(S + "lime/Diffuse.jpg"))
    no = rd(S + "lime/nor_gl.jpg")
    ro = rd(S + "lime/Rough.jpg", "L")
    g = np.random.default_rng(12)
    L = c.shape[0]
    k = L / 1024
    tiles = [
        (24, 4, 346, 206),
        (356, 4, 658, 206),
        (668, 4, 1020, 206),
        (66, 218, 470, 450),
        (482, 218, 704, 450),
        (714, 218, 1020, 450),
        (4, 462, 308, 692),
        (320, 462, 600, 692),
        (610, 462, 930, 692),
        (72, 706, 316, 1014),
        (328, 706, 574, 1014),
        (584, 706, 830, 1014),
        (842, 706, 1020, 1014),
    ]
    P = 840
    O = np.zeros((n, n, 3), np.float32)
    N = np.zeros((n, n, 3), np.float32)
    R = np.zeros((n, n), np.float32)
    st = 560
    m0 = np.array([0.40, 0.31, 0.19], np.float32)
    y_, x_ = np.mgrid[0:P, 0:P]
    d0 = np.minimum(np.minimum(x_, P - 1 - x_), np.minimum(y_, P - 1 - y_)).astype(np.float32)
    for y in range(0, n, st):
        for x in range(0, n, st):
            for _ in range(200):
                a, b, e, f = (int(v * k) for v in tiles[g.integers(len(tiles))])
                if e - a > P and f - b > P:
                    break
            u, v = g.integers(a, e - P), g.integers(b, f - P)
            q = c[v : v + P, u : u + P].copy()
            q *= (m0 / av(q)) * g.uniform(0.96, 1.04)
            z = no[v : v + P, u : u + P].copy()
            r = ro[v : v + P, u : u + P].copy()
            if g.random() < 0.5:
                q = q[:, ::-1]
                z = z[:, ::-1].copy()
                z[..., 0] = 1 - z[..., 0]
                r = r[:, ::-1]
            w = np.asarray(
                Image.fromarray(g.normal(0, 1, (9, 9)).astype(np.float32)).resize((P, P), Image.BICUBIC)
            ) + 0.4 * np.asarray(
                Image.fromarray(g.normal(0, 1, (50, 50)).astype(np.float32)).resize((P, P), Image.BICUBIC)
            )
            t = np.clip((d0 - 90 + w * 55) / 70, 0, 1) * np.clip(d0 / 12, 0, 1)
            t = t * t * (3 - 2 * t)
            if not O[y : y + 1, x : x + 1].any():
                t = np.maximum(t, 0)
            iy = (np.arange(P) + y) % n
            ix = (np.arange(P) + x) % n
            J = np.ix_(iy, ix)
            em = R[J] == 0
            t = np.where(em, 1.0, t).astype(np.float32)
            O[J] = O[J] * (1 - t[..., None]) + q * t[..., None]
            N[J] = N[J] * (1 - t[..., None]) + z * t[..., None]
            R[J] = R[J] * (1 - t) + r * t
    f = low(O, 512)
    O = O / f * (f * 0.35 + av(O) * 0.65)
    d = O / av(O)
    g_ = d.mean(-1, keepdims=True)
    d = g_ + (d - g_) * 0.8
    O = np.clip(d, 0, 1.6) * np.array([0.56, 0.495, 0.405], np.float32)  # a paler stone, its marks kept
    put("slab_a", enc(O))
    put("slab_n", np.stack([N[..., 0], N[..., 1], np.clip(R * 0.55 + 0.05, 0, 1)], -1))


def wall():
    c = lin(rd(S + "plaster/Diffuse.jpg"))
    d = c / av(c)
    g = d.mean(-1, keepdims=True)
    d = np.clip(1 + (g - 1) * 1.7 + (d - g) * 0.5, 0.3, 1.5)
    put("wall_a", enc(d * np.array([0.60, 0.575, 0.53], np.float32)))
    n = rd(S + "plaster/nor_gl.jpg")
    put("wall_n", np.stack([n[..., 0], n[..., 1], rd(S + "plaster/Rough.jpg", "L")], -1))


def leaf():
    """Each photographed leaf pulled straight: every row of the strip runs from one edge of the blade to the other."""
    h = {"User-Agent": "asset-fetch/1.0"}
    g = lambda u: urllib.request.urlopen(urllib.request.Request(u, headers=h), timeout=100).read()
    D = S + "leaf/"
    os.makedirs(D, exist_ok=True)
    if not os.path.exists(D + "a.png"):
        j = json.loads(g("https://api.polyhaven.com/files/shrub_02"))
        open(D + "d.jpg", "wb").write(g(j["Diffuse"]["4k"]["jpg"]["url"]))
        open(D + "a.png", "wb").write(g(j["Alpha"]["4k"]["png"]["url"]))
    c = lin(rd(D + "d.jpg"))
    a = rd(D + "a.png", "L") > 0.5
    H, W = a.shape
    k = W / 1000
    out = []
    for x0, x1, y0, y1 in (
        (170, 308, 300, 815),
        (518, 622, 330, 815),
        (683, 796, 418, 815),
        (836, 946, 415, 812),
        (716, 775, 45, 400),
    ):
        s = np.zeros((1024, 256, 3), np.float32)
        mid = (x0 + x1) / 2 * k
        E = []
        ys = np.linspace(y0 * k, y1 * k, 1024)
        for y in ys:
            m = a[int(y), int(x0 * k) : int(x1 * k)]
            e = np.flatnonzero(np.diff(np.r_[0, m.astype(int), 0]))
            r = list(zip(e[::2], e[1::2]))
            E.append(max(r, key=lambda q: q[1] - q[0]) if r else (np.nan, np.nan))
        E = np.array(E, float)
        i = np.arange(1024)
        for q in (0, 1):
            ok = ~np.isnan(E[:, q])
            v = np.interp(i, i[ok], E[ok, q])
            E[:, q] = np.convolve(np.pad(v, 12, "edge"), np.ones(25) / 25, "valid")
        for r, y in enumerate(ys):
            u = x0 * k + E[r, 0] + (E[r, 1] - E[r, 0]) * (0.04 + 0.92 * np.linspace(0, 1, 256))
            i0 = np.clip(u.astype(int), 0, W - 2)
            f = (u - i0)[:, None]
            s[r] = c[int(y), i0] * (1 - f) + c[int(y), i0 + 1] * f
        d = s / av(s)
        out.append(np.clip(0.30 + 0.70 * d, 0, 2.2) * 0.42)
    put("leaf_photo", enc(np.concatenate(out, 1)))


if __name__ == "__main__":
    slab()
    wall()
    leaf()
