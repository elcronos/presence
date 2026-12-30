"""Cross-view calibration check: unproject view A's depth, project into B, compare depths. python check.py DIR"""

import json, sys, numpy as np

D = sys.argv[1]
V = json.load(open(D + "/cams.json"))["views"]
rng = np.random.default_rng(0)


def load(v):
    return np.fromfile(f"{D}/{v['name']}.f32", "<f4").reshape(v["h"], v["w"], 8)


im = {}
bad = 0
for i, a in enumerate(V):
    A = im[a["name"]] = load(a)
    ys, xs = np.nonzero(A[..., 3] > 0.99)
    k = rng.choice(len(ys), min(4000, len(ys)), False)
    ys, xs = ys[k], xs[k]
    z = A[ys, xs, 4]
    c = np.stack([(xs + 0.5 - a["cx"]) / a["fx"] * z, (ys + 0.5 - a["cy"]) / a["fy"] * z, z], 1)
    w = (c - a["t"]) @ np.array(a["R"])
    vals = []
    for b in V[:18]:
        if b is a or b["name"] not in im:
            continue
        q = w @ np.array(b["R"]).T + b["t"]
        f = q[:, 2] > 0.1
        q = q[f]
        u = np.floor(q[:, 0] / q[:, 2] * b["fx"] + b["cx"]).astype(int)
        v = np.floor(q[:, 1] / q[:, 2] * b["fy"] + b["cy"]).astype(int)
        o = (u >= 0) & (v >= 0) & (u < b["w"]) & (v < b["h"])
        if o.sum() < 200:
            continue
        zb = im[b["name"]][v[o], u[o], 4]
        r = np.abs(zb / q[o, 2] - 1)
        vals.append((r < 0.02).mean())  # occlusion makes some pixels disagree legitimately
    if vals:
        print(
            a["name"],
            a["split"],
            "fovy %.1f" % np.degrees(2 * np.arctan(a["h"] / 2 / a["fy"])),
            "best agreement %.3f  median %.3f" % (max(vals), np.median(vals)),
        )
