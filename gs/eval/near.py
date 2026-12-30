"""Compares splats and engine against the path tracer on the property itself: pixels nearer than 13.5 m, so sky and backdrop trees do not count.
python near.py DATA SPLATS ENGINE OUT.json"""

import sys, json, numpy as np

D, S, E, O = sys.argv[1:5]
disp = lambda x: 1.055 * np.maximum(1 - np.exp(-1.2 * np.maximum(x, 0)), 0.0031308) ** (1 / 2.4) - 0.055
rows = []
for v in json.load(open(D + "/cams.json"))["views"]:
    if v["split"] != "test":
        continue
    W, H = v["w"], v["h"]
    g = np.fromfile(f"{D}/{v['name']}.f32", "<f4").reshape(H, W, 8)
    m = (g[..., 3] > 0.99) & (g[..., 4] > 0) & (g[..., 4] < 13.5)
    r = dict(view=v["name"], cat=v["cat"], pixels=float(m.mean()))
    for k, d in (("splats", S), ("engine", E)):
        q = np.fromfile(f"{d}/{v['name']}.f32", "<f4").reshape(H, W, -1)
        e = disp(q[..., :3][m]) - disp(g[..., :3][m])
        r[k + "_psnr"] = float(-10 * np.log10((e**2).mean()))
        r[k + "_bias"] = [round(float(x), 4) for x in e.mean(0)]
    rows.append(r)
    print(
        r["view"],
        r["cat"],
        round(r["pixels"], 2),
        round(r["splats_psnr"], 2),
        round(r["engine_psnr"], 2),
        r["engine_bias"],
    )
M = {k: float(np.mean([r[k] for r in rows])) for k in ("splats_psnr", "engine_psnr")}
print(M)
json.dump(dict(mean=M, views=rows), open(O, "w"), indent=1)
