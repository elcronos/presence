"""Error by surface type in the stand-in scene (boxes in the runtime frame): python regions.py DATA PRED"""

import json, sys, numpy as np

D, P = sys.argv[1:3]


def disp(x):
    x = 1 - np.exp(-1.2 * np.maximum(x, 0))
    return np.where(x < 0.0031308, 12.92 * x, 1.055 * x ** (1 / 2.4) - 0.055)


acc = {}
for v in json.load(open(D + "/cams.json"))["views"]:
    if v["split"] != "test":
        continue
    W, H = v["w"], v["h"]
    g = np.fromfile(f"{D}/{v['name']}.f32", "<f4").reshape(H, W, 8)
    q = np.fromfile(f"{P}/{v['name']}.f32", "<f4").reshape(H, W, -1)
    z = g[..., 4]
    y, x = np.mgrid[:H, :W] + 0.5
    c = np.stack([(x - v["cx"]) / v["fx"] * z, (y - v["cy"]) / v["fy"] * z, z], -1)
    w = (c - v["t"]) @ np.array(v["R"])
    e = ((disp(g[..., :3]) - disp(q[..., :3])) ** 2).mean(-1)
    X, Y, Z = w[..., 0], w[..., 1], w[..., 2]
    ok = g[..., 3] > 0.99
    m = {
        "glossy wood floor": ok & (Z > 0) & (Y < 0.005),
        "plaster walls/ceiling": ok
        & (Z > 0)
        & (Y > 0.02)
        & ((np.abs(X) > 3.19) | (Z > 5.19) | (Y > 2.89) | (Z < 0.01)),
        "plant and pot": ok
        & (Y > 0.01)
        & (np.hypot(X - 1.75, Z - 1) < 1.1)
        & (np.abs(X) < 3.18)
        & (Z > 0.02),
        "metal frame and sill": ok & (Z <= 0.001) & (Z > -0.249) & (np.abs(X) < 1.3),
        "limestone terrace": ok & (Z < -0.26) & (Z > -2.05) & (Y < 0),
        "grass and soil": ok & (Z < -2.05) & (Z > -5.95),
        "fence": ok & (Z < -5.95),
    }
    for k, k_ in m.items():
        a = acc.setdefault(k, [0, 0])
        a[0] += e[k_].sum()
        a[1] += int(k_.sum())
for k, (e, n) in acc.items():
    print(f"{k:24s} PSNR {-10 * np.log10(e / n):.2f}  ({n} px)")
