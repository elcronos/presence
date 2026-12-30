"""Held-out evaluation: python evaluate.py --data DIR --pred DIR --out IMAGES_DIR --json F.json [--prefix standin] [--no-images]
PSNR/SSIM are computed on display-referred images, d(x) = sRGB(1 - exp(-1.2 x)), over black where the ground truth is transparent (sky).
"""

import argparse, json, os
import numpy as np
from PIL import Image
from scipy.ndimage import correlate1d


def disp(x):
    x = 1 - np.exp(-1.2 * np.maximum(x, 0))
    return np.where(x < 0.0031308, 12.92 * x, 1.055 * x ** (1 / 2.4) - 0.055)


def ssim(a, b):
    k = np.exp(-np.arange(-5, 6) ** 2 / 4.5)
    k /= k.sum()
    g = lambda x: correlate1d(correlate1d(x, k, 0, mode="reflect"), k, 1, mode="reflect")
    ma, mb = g(a), g(b)
    va, vb, c = g(a * a) - ma * ma, g(b * b) - mb * mb, g(a * b) - ma * mb
    return float(
        (((2 * ma * mb + 1e-4) * (2 * c + 9e-4)) / ((ma * ma + mb * mb + 1e-4) * (va + vb + 9e-4)))[
            5:-5, 5:-5
        ].mean()
    )


def psnr(a, b):
    return float(-10 * np.log10(((a - b) ** 2).mean()))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--data", required=True)
    p.add_argument("--pred", required=True)
    p.add_argument("--out")
    p.add_argument("--json")
    p.add_argument("--prefix", default="view")
    p.add_argument("--split", default="test")
    a = p.parse_args()
    rows = []
    for v in json.load(open(a.data + "/cams.json"))["views"]:
        if v["split"] != a.split:
            continue
        W, H = v["w"], v["h"]
        g = np.fromfile(f"{a.data}/{v['name']}.f32", "<f4").reshape(H, W, 8).astype("f8")
        q = np.fromfile(f"{a.pred}/{v['name']}.f32", "<f4").reshape(H, W, -1).astype("f8")
        A, B = disp(g[..., :3]), disp(q[..., :3])
        r = dict(view=v["name"], cat=v["cat"], psnr=psnr(A, B), ssim=ssim(A, B))
        err = np.abs(A - B)
        ok = (g[..., 4] > 0) & (g[..., 3] > 0.99) & (q[..., 3] > 0.9)
        if q.shape[-1] == 5:
            r["median_rel_depth_error"] = float(
                np.median(np.abs(q[..., 4][ok] / q[..., 3][ok] / g[..., 4][ok] - 1))
            )
        r["hole_fraction"] = float(((g[..., 3] > 0.99) & (q[..., 3] < 0.9)).mean())
        r["haze_fraction_sky"] = float(((g[..., 3] < 0.01) & (q[..., 3] > 0.05)).mean())
        rows.append(r)
        if a.out:
            os.makedirs(a.out, exist_ok=True)
            s = np.ones((H, 6, 3))
            Image.fromarray(
                (np.concatenate([A, s, B, s, (err * 4).clip(0, 1)], 1) * 255 + 0.5).clip(0, 255).astype("u1")
            ).save(f"{a.out}/{a.prefix}_{v['cat']}_{v['name'].split('_')[-1]}.jpg", quality=88)
    cats = list(dict.fromkeys(r["cat"] for r in rows))
    S = lambda k, R: float(np.mean([r[k] for r in R]))
    out = dict(
        views=rows,
        categories={c: {k: S(k, [r for r in rows if r["cat"] == c]) for k in ("psnr", "ssim")} for c in cats},
        mean=dict(psnr=S("psnr", rows), ssim=S("ssim", rows)),
    )
    for c in cats:
        print(f"{c:10s} PSNR {out['categories'][c]['psnr']:.2f}  SSIM {out['categories'][c]['ssim']:.4f}")
    print(f"{'mean':10s} PSNR {out['mean']['psnr']:.2f}  SSIM {out['mean']['ssim']:.4f}")
    if a.json:
        json.dump(out, open(a.json, "w"), indent=1)


main()
