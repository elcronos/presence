"""python view.py out.png a.f32 [b.f32 ...] [--exp E] : quick contact sheet (colour, depth) of generated views, 512x384 assumed unless cams.json is alongside"""

import sys, numpy as np, json, os
from PIL import Image


def srgb(x):
    x = np.clip(x, 0, 1)
    return np.where(x < 0.0031308, 12.92 * x, 1.055 * x ** (1 / 2.4) - 0.055)


if __name__ == "__main__":
    e = 1.0
    a = sys.argv[2:]
    if "--exp" in a:
        i = a.index("--exp")
        e = float(a[i + 1])
        del a[i : i + 2]
    rows = []
    for f in a:
        d = np.fromfile(f, "<f4").reshape(384, 512, 8)
        z = d[..., 4]
        rows.append(
            np.concatenate(
                [
                    srgb(d[..., :3] * e),
                    np.repeat((z / 8).clip(0, 1)[..., None], 3, 2),
                    d[..., 5:8] * 0.5 + 0.5,
                ],
                1,
            )[::2, ::2]
        )
    Image.fromarray((np.concatenate(rows) * 255).astype("u1")).save(sys.argv[1])
