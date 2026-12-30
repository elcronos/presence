import os

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
import json, os, sys, io, urllib.request, numpy as np
from concurrent.futures import ThreadPoolExecutor
from PIL import Image

sys.path.insert(0, os.path.dirname(__file__))
from materials import MATS

B = ROOT + "/build/"
SRC = B + "src/"
T = B + "tex/"
W = ROOT + "/web/assets/tex/"
for d in (SRC, T, W):
    os.makedirs(d, exist_ok=True)


def get(u):
    return urllib.request.urlopen(
        urllib.request.Request(u, headers={"User-Agent": "asset-fetch/1.0"}), timeout=60
    ).read()


def fetch(id_):
    out = {}
    f = json.loads(get("https://api.polyhaven.com/files/" + id_))
    for key, names in (
        ("d", ("Diffuse", "coll1", "diff")),
        ("n", ("nor_gl",)),
        ("r", ("Rough", "rough")),
        ("o", ("AO", "ao")),
    ):
        for n in names:
            if n in f:
                p = f"{SRC}{id_}_{key}.jpg"
                if not os.path.exists(p):
                    open(p, "wb").write(get(f[n]["2k"]["jpg"]["url"]))
                out[key] = p
                break
    return out


lin = lambda c: np.where(c <= 0.04045, c / 12.92, ((c + 0.055) / 1.055) ** 2.4)
srgb = lambda c: np.where(c <= 0.0031308, c * 12.92, 1.055 * np.clip(c, 0, None) ** (1 / 2.4) - 0.055)


def noise(n, beta, seed, ax=1.0, ay=1.0):
    r = np.random.default_rng(seed)
    f = np.fft.rfft2(r.standard_normal((n, n)).astype(np.float32))
    y = np.fft.fftfreq(n)[:, None] * n * ay
    x = np.fft.rfftfreq(n)[None] * n * ax
    k = np.hypot(x, y)
    k[0, 0] = 1
    o = np.fft.irfft2(f * k ** (-beta / 2), (n, n))
    o -= o.mean()
    return (o / o.std()).astype(np.float32)


def h2n(h, m, px, s=1.0):  # height in metres -> tangent normal (GL)
    d = m / px
    gx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) / (2 * d)
    gy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) / (2 * d)
    nx, ny = -gx * s, gy * s
    l = np.sqrt(nx * nx + ny * ny + 1)
    return nx / l, ny / l


ss = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))


def travertine(n, m):  # vein-cut: strata along u, elongated pores that follow the strata
    warp = noise(n, 3.2, 1, 1, 1) * 0.9
    y = np.arange(n)[:, None] / n
    a = noise(n, 2.3, 2, 14, 1)
    b = noise(n, 1.9, 3, 22, 1)
    c = noise(n, 2.6, 4, 3, 1)
    band = 0.55 * np.sin(2 * np.pi * (9 * y + 0.10 * warp)) + 0.6 * a + 0.35 * b
    base = np.array([0.64, 0.575, 0.48])
    dark = np.array([0.50, 0.42, 0.325])
    pale = np.array([0.73, 0.68, 0.60])
    t = ss(-1.6, 1.8, band)[..., None]
    col = dark * (1 - t) + base * t
    u = ss(0.6, 2.2, c + 0.4 * a)[..., None]
    col = col * (1 - u) + pale * u
    p = noise(n, 1.15, 5, 7, 1.6)
    reg = ss(-0.2, 1.3, noise(n, 2.4, 6, 5, 1) + 0.5 * a)
    pore = ss(2.05, 2.5, p + 0.55 * reg)
    fine = ss(2.4, 2.9, noise(n, 0.6, 7, 3, 1.3) + 0.4 * reg)
    hole = np.clip(pore + fine * 0.7, 0, 1)
    col = col * (1 - 0.62 * hole[..., None]) * (1 + 0.02 * noise(n, 1.0, 8)[..., None])
    h = -0.0011 * hole + 0.00002 * noise(n, 1.6, 9)
    return col, h, 0.34 + 0.30 * hole + 0.05 * b * 0.5, 1 - 0.55 * hole


def limestone(n, m):  # sawn coastal limestone: shell flecks, small voids, soft staining
    a = noise(n, 2.4, 11)
    b = noise(n, 1.2, 12)
    c = noise(n, 3.0, 13)
    col = (
        np.array([0.60, 0.535, 0.435])
        * (1 + 0.055 * a + 0.045 * b)[..., None]
        * (1 + np.array([0.0, -0.012, -0.03]) * c[..., None])
    )
    v = ss(2.1, 2.7, noise(n, 0.8, 14) + 0.35 * a)
    f = ss(2.3, 2.8, noise(n, 0.5, 15))
    col = col * (1 - 0.45 * v[..., None]) + f[..., None] * 0.09
    return col, -0.0009 * v + 0.00011 * b + 0.0002 * a, np.clip(0.74 + 0.05 * a, 0, 1), 1 - 0.45 * v


def art(n, m):  # original abstract: three fields of dry-brushed mineral pigment on raw canvas
    y, x = np.mgrid[0:n, 0:n] / n
    col = np.ones((n, n, 3)) * np.array([0.66, 0.60, 0.50])
    h = np.zeros((n, n), np.float32)
    wv = 0.5 + 0.25 * np.sin(x * n * 2 * np.pi / 5) + 0.25 * np.sin(y * n * 2 * np.pi / 5)
    w = noise(n, 2.6, 21)

    def field(cy, cx, ry, rx, rot, c, sd, dens):
        nonlocal col, h
        X, Y = x - cx, y - cy
        u = X * np.cos(rot) + Y * np.sin(rot)
        v = -X * np.sin(rot) + Y * np.cos(rot)
        d = (np.abs(u / rx) ** 2.6 + np.abs(v / ry) ** 2.6) + 0.13 * w + 0.05 * noise(n, 1.8, sd)
        brush = noise(n, 1.5, sd + 1, 1, 16)
        a = (1 - ss(0.86, 1.02, d)) * np.clip(dens + 0.16 * brush - 0.25 * (wv > 0.8), 0, 1)
        col = col * (1 - a[..., None]) + np.array(c) * (1 + 0.08 * brush[..., None]) * a[..., None]
        h += a * (0.0004 + 0.00012 * brush)

    field(0.33, 0.40, 0.20, 0.30, -0.06, (0.36, 0.155, 0.075), 30, 0.93)
    field(0.63, 0.60, 0.17, 0.27, 0.10, (0.075, 0.085, 0.075), 34, 0.95)
    field(0.50, 0.30, 0.045, 0.25, 1.2, (0.70, 0.50, 0.27), 38, 0.85)
    return np.clip(col, 0, 1), h + 0.00005 * wv, np.full((n, n), 0.78), np.ones((n, n))


def mags(n, m):  # 4 covers in a 2x2 atlas: quiet architectural compositions, no real mastheads
    col = np.ones((n, n, 3))
    H = n // 2
    y, x = np.mgrid[0:H, 0:H] / H
    r = np.random.default_rng(5)
    pal = [
        ((0.72, 0.68, 0.60), (0.30, 0.17, 0.10), (0.55, 0.42, 0.30)),
        ((0.13, 0.15, 0.13), (0.62, 0.55, 0.44), (0.35, 0.38, 0.30)),
        ((0.80, 0.78, 0.73), (0.10, 0.10, 0.10), (0.62, 0.33, 0.18)),
        ((0.42, 0.47, 0.48), (0.78, 0.74, 0.66), (0.16, 0.19, 0.22)),
    ]
    for i, (bg, c1, c2) in enumerate(pal):
        t = np.ones((H, H, 3)) * bg
        t *= (1 - 0.12 * y)[..., None]
        if i == 0:
            t[(y > 0.35) & (y < 0.92) & (x > 0.1) & (x < 0.9)] = c2
            t[((x - 0.5) ** 2 / 0.07 + (np.clip(0.92 - y, 0, 1)) ** 2 / 0.16 < 1) & (y < 0.92)] = c1
        if i == 1:
            t[(x > 0.0) & (y > 0.45 + 0.35 * x)] = c1
            t[(y > 0.70) & (x < 0.6)] = c2
        if i == 2:
            t[(np.abs(x - 0.3) < 0.12) & (y > 0.3)] = c1
            t[(y > 0.62) & (x > 0.42)] = c2
        if i == 3:
            t[(y > 0.25) & (y < 0.95) & (np.floor(x * 9) % 2 == 0)] = c1
            t[y > 0.8] = c2
        for k in range(9):  # masthead-like bars
            if r.random() < 0.85:
                t[(y > 0.07) & (y < 0.155) & (x > 0.1 + k * 0.07) & (x < 0.145 + k * 0.07)] = (
                    c1 if i != 2 else c1
                )
        col[(i // 2) * H : (i // 2 + 1) * H, (i % 2) * H : (i % 2 + 1) * H] = t
    return col, np.zeros((n, n)), np.full((n, n), 0.30), np.ones((n, n))


def load(p, px, mode="RGB"):
    return np.asarray(Image.open(p).convert(mode).resize((px, px), Image.LANCZOS), np.float32) / 255


def one(k):
    s = MATS[k]
    px = s["px"]
    if s["src"].startswith("proc:"):
        col, h, r, ao = globals()[s["src"][5:]](px, s["m"])
        nx, ny = h2n(h, s["m"], px)
    else:
        try:
            f = fetch(s["src"])
        except Exception:
            f = fetch(s["alt"])
        col = lin(load(f["d"], px))
        g = col @ np.array([0.2126, 0.7152, 0.0722])
        col = col * (1 - s["desat"]) + g[..., None] * s["desat"]
        if "level" in s:
            rel = col / col.mean((0, 1))
            rel = 1 + (rel - 1) * (1 - s.get("flat", 0))
            rel = np.clip(rel, 0.05, None) ** s.get("contrast", 1)
            rel /= rel.mean((0, 1))
            col = rel * np.array(s["level"])
        else:
            col = col * np.array(s["tint"])
        nn = load(f["n"], px) * 2 - 1
        nx, ny = nn[..., 0] * s["nrm"], nn[..., 1] * s["nrm"]
        r = load(f["r"], px, "L") * s["rough"][0] + s["rough"][1]
        ao = load(f["o"], px, "L") if "o" in f else np.ones((px, px))
    col = np.clip(col, 0.012, 0.86)
    A = (srgb(col) * 255 + 0.5).astype(np.uint8)
    N = (
        np.clip(np.stack([nx * 0.5 + 0.5, ny * 0.5 + 0.5, np.clip(r, 0.04, 1), ao], -1), 0, 1) * 255 + 0.5
    ).astype(np.uint8)
    Image.fromarray(A).save(f"{T}{k}_a.png")
    Image.fromarray(N[..., :3]).save(f"{T}{k}_n.png")
    Image.fromarray(A).save(f"{W}{k}_a.webp", quality=90, method=2)
    Image.fromarray(N[..., :3]).save(f"{W}{k}_n.webp", quality=93, method=2)
    return k, col.mean((0, 1)).round(3).tolist(), float(np.mean(r).round(2))


if __name__ == "__main__":
    ks = sys.argv[1:] or list(MATS)
    with ThreadPoolExecutor(3) as ex:
        for r in ex.map(one, ks):
            print(*r)
    ims = [Image.open(f"{T}{k}_a.png").resize((240, 240)) for k in MATS if os.path.exists(f"{T}{k}_a.png")]
    S = Image.new("RGB", (9 * 244, 2 * 244))
    for i, im in enumerate(ims):
        S.paste(im, (i % 9 * 244, i // 9 * 244))
    S.save("/tmp/mats.jpg")
