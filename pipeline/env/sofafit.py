"""Seat height correction: the cloth solve inflated the seat cushions to 0.62 m; the sofa is specified, and simulated, with a 0.43 m
seat. Seat cushions are compressed towards the deck and whatever rests on them follows. Shapes, folds and UVs are kept.
"""

import os

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
import sys, os, numpy as np, bpy

DECK, CROWN, TOP = 0.27, 0.625, 0.452


def warp(co, soft):  # Blender axes: z up, sofa inner width x -2.1..0.1
    z = co[:, 2]
    k = (TOP - DECK) / (CROWN - DECK)
    n = np.where(z < CROWN, DECK + (np.maximum(z, DECK) - DECK) * k, z - (CROWN - TOP))
    n = np.where(z < DECK, z, n)
    w = 1.0
    if soft:
        s = np.clip((0.11 - co[:, 0]) / 0.15, 0, 1)
        w = s * s * (3 - 2 * s)
        f = np.clip((-co[:, 1] - 3.72) / 0.10, 0, 1)
        w = w * f
    co[:, 2] = z + (n - z) * w
    return co


def get(me):
    c = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", c)
    return c.reshape(-1, 3)


def put(me, c):
    me.vertices.foreach_set("co", c.ravel())
    me.update()


def objects():
    n = []
    for o in bpy.data.objects:
        if (
            o.type == "MESH"
            and o.name.startswith(("seat", "back0", "back1", "throw"))
            and not o.get("fitted")
        ):
            M = np.array(o.matrix_world)
            c = get(o.data) @ M[:3, :3].T + M[:3, 3]
            c = warp(c.astype(np.float32), o.name.startswith("throw") and not o.name.startswith("throw_cush"))
            I = np.linalg.inv(M)
            put(o.data, (c @ I[:3, :3].T + I[:3, 3]).astype(np.float32))
            o["fitted"] = 1
            n.append(o.name)
    print("fitted", n)


def joined(o):
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components as CC

    if o.get("fitted"):
        return print("already fitted")
    me = o.data
    c = get(me)
    e = np.empty(len(me.edges) * 2, np.int32)
    me.edges.foreach_get("vertices", e)
    e = e.reshape(-1, 2)
    n, l = CC(coo_matrix((np.ones(len(e)), (e[:, 0], e[:, 1])), (len(c),) * 2), False)
    ml = np.zeros(len(c), np.int32) - 1
    for p in me.polygons:
        ml[p.vertices[0]] = p.material_index
    names = [m.name for m in me.materials]
    k = 0
    order = np.argsort(l, kind="stable")
    st = np.r_[0, np.cumsum(np.bincount(l, minlength=n))]
    for i in range(n):
        v = order[st[i] : st[i + 1]]
        q = c[v]
        m = ml[v]
        m = m[m >= 0]
        if not len(m) or not names[m[0]].startswith("linen"):
            continue
        lo, hi = q.min(0), q.max(0)
        if hi[1] > -3.7 or lo[1] < -4.9 or lo[0] < -2.45 or hi[0] > 0.65:
            continue
        if names[m[0]] == "linen" and len(v) < 3000:
            print("frame part kept", lo.round(2), hi.round(2), len(v))
            continue
        print("moved", names[m[0]], lo.round(2), hi.round(2), len(v))
        c[v] = warp(q, names[m[0]] == "linen_throw")
        k += 1
    put(me, c)
    o["fitted"] = 1


if __name__ == "__main__":
    f = (ROOT + "/build/") + sys.argv[1]
    bpy.ops.wm.open_mainfile(filepath=f)
    joined(bpy.data.objects["LM_interior"]) if "prep" in f else objects()
    bpy.ops.wm.save_mainfile(compress="prep" not in f)
