"""After small changes to the furnishings: give every surface that has not moved the light-map position it had in an earlier export, so its
baked light stays valid. keepuv.py old_env.pbin old_env.json. Run after bake.py prep; faces without a match are listed and need a patch.
"""

import os

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
import sys, json, os
import numpy as np, bpy
from scipy.spatial import cKDTree

B = ROOT + "/build/"
f = open(sys.argv[1], "rb").read()


def head(b):
    i = b.index(b"{")
    s, e = json.JSONDecoder().raw_decode(b[i : i + 20000].decode("latin1"))
    return s["streams"]


H = head(f)
T = {"f32": np.float32, "u32": np.uint32, "i16": np.int16, "u8": np.uint8}


def st(k, b):
    v = H[k]
    return np.frombuffer(f, T[v["type"]], v["count"] * v["n"], b + v["offset"]).reshape(v["count"], v["n"])


import struct

L = struct.unpack_from("<I", f, 4)[0]
base = 8 + L
pos = st("pos", base)
ext = st("ext", base).ravel()
idx = st("idx", base).ravel()
D = json.load(open(sys.argv[2]))["draws"]
bpy.ops.wm.open_mainfile(filepath=B + "prep.blend")
for name, at in (("LM_interior", 0), ("LM_exterior", 1)):
    t = np.concatenate([idx[d["first"] : d["first"] + d["count"]] for d in D if d["atlas"] == at]).reshape(
        -1, 3
    )
    p = pos[t]
    p = np.stack([p[..., 0], -p[..., 2], p[..., 1]], -1)
    e = ext[t]
    uvo = np.stack([(e & 65535) / 65535, (e >> 16) / 65535], -1).astype(np.float32)
    o = bpy.data.objects[name]
    me = o.data
    me.calc_loop_triangles()
    m = len(me.loop_triangles)
    lt = np.empty(m * 3, np.int32)
    me.loop_triangles.foreach_get("loops", lt)
    lt = lt.reshape(-1, 3)
    vi = np.empty(len(me.loops), np.int32)
    me.loops.foreach_get("vertex_index", vi)
    co = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    q = co[vi[lt]]
    sig = lambda a: np.c_[
        a.mean(1),
        np.sort(np.linalg.norm(a - np.roll(a, 1, 1), axis=2), 1),
        0.02
        * np.cross(a[:, 1] - a[:, 0], a[:, 2] - a[:, 0])
        / np.maximum(np.linalg.norm(np.cross(a[:, 1] - a[:, 0], a[:, 2] - a[:, 0]), axis=1), 1e-12)[:, None],
    ]
    d, j = cKDTree(sig(p)).query(sig(q))
    ok = d < 2e-5 * 50
    uv = np.empty(len(me.loops) * 2, np.float32)
    l = me.uv_layers["LM"].data
    l.foreach_get("uv", uv)
    uv = uv.reshape(-1, 2)
    was = uv.copy()
    c = np.linalg.norm(q[:, :, None] - p[j][:, None], axis=3).argmin(2)
    new = np.take_along_axis(uvo[j], c[..., None].repeat(2, 2), 1)
    uv[lt[ok].ravel()] = new[ok].reshape(-1, 2)
    v = uvo
    print(
        name,
        "triangles",
        m,
        "old",
        len(t),
        "unmatched",
        int((~ok).sum()),
        "max distance",
        float(d[ok].max()),
        "moved in the atlas by",
        np.abs(uv - was).max(0),
        "range v",
        v.min(),
        v.max(),
    )
    if (~ok).any():
        mi = np.empty(m, np.int32)
        me.loop_triangles.foreach_get("material_index", mi)
        print(
            {me.materials[k].name: int(((mi == k) & ~ok).sum()) for k in np.unique(mi[~ok])},
            q[~ok].reshape(-1, 3).min(0),
            q[~ok].reshape(-1, 3).max(0),
        )
    l.foreach_set("uv", uv.ravel())
bpy.ops.wm.save_mainfile(compress=False)
print("KEPT")
