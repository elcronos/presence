"""Turns engine.mjs output into the evaluator's layout: python engine_pred.py DATA ENGINE_DIR. Sky is masked with the reference alpha, as for splats."""

import sys, json, numpy as np

d, e = sys.argv[1:3]
for v in json.load(open(d + "/cams.json"))["views"]:
    if v["split"] != "test":
        continue
    W, H = v["w"], v["h"]
    a = np.fromfile(f"{e}/{v['name']}.f16", "<f2").reshape(H, -1, 4)[:, :W].astype("f4")
    g = np.fromfile(f"{d}/{v['name']}.f32", "<f4").reshape(H, W, 8)[..., 3:4]
    np.concatenate([a[..., :3] * g, g], -1).astype("<f4").tofile(f"{e}/{v['name']}.f32")
