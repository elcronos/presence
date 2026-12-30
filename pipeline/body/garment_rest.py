"""Undraped, enlarged garments (shirt, trousers) as clean quad meshes in the bind pose; rest state of the cloth simulation."""

from common import *
from subd import *
from native import Grid
import bpy
from scipy.spatial import ConvexHull
from scipy.ndimage import gaussian_filter1d as gf

d = pickle.load(open(W + "stage0.pkl", "rb"))
P = d["P"]
hd, tl = d["hd"], d["tl"]
A = np.load(W + "w0.npy")
bn = [b["name"] for b in json.load(open(W + "bones0.json")) if not b["name"].startswith("watch")]
bi = {n: i for i, n in enumerate(bn)}
body = np.unique(np.concatenate([f for f, g in zip(d["fv"], d["fg"]) if g == "body"]))
isb = np.zeros(len(P), bool)
isb[body] = 1
Asum = lambda pre: A[:, [bi[n] for n in bn if n.startswith(pre)]].sum(1)
Bt = tri_f = np.array(
    [[f[0], f[i], f[i + 1]] for f, g in zip(d["fv"], d["fg"]) if g == "body" for i in range(1, len(f) - 1)]
)
_S, _q, _c = catmull(len(P), [f for f, g in zip(d["fv"], d["fg"]) if g == "body"])
_u = np.unique(_q)
P = np.asarray(_S @ P)[_u]
A = np.asarray(_S @ A)[_u]
isb = np.ones(len(P), bool)
arm = Asum(("upperarm", "lowerarm", "hand", "index", "middle", "ring", "pinky", "thumb"))
NA = 96
an = np.linspace(0, 2 * np.pi, NA, endpoint=False)


def slice_ring(y, sel, c, h=0.012):
    v = P[isb & sel & (np.abs(P[:, 1] - y) < h)][:, [0, 2]]
    if len(v) < 8:
        return None
    q = v[ConvexHull(v).vertices] - c
    r = np.zeros(NA)
    # support-style radius: ray vs hull edges
    a, b = q, np.roll(q, -1, 0)
    for i, t in enumerate(an):
        dr = np.array([np.cos(t), np.sin(t)])
        e = b - a
        de = dr[0] * (-e[:, 1]) + e[:, 0] * dr[1]
        s = (a[:, 0] * (-e[:, 1]) + e[:, 0] * a[:, 1]) / np.where(abs(de) < 1e-12, 1e-12, de)
        u = (dr[0] * a[:, 1] - dr[1] * a[:, 0]) / np.where(abs(de) < 1e-12, 1e-12, de)
        m = (s > 0) & (u >= -1e-6) & (u <= 1 + 1e-6)
        r[i] = s[m].max() if m.any() else np.nan
    return r


def tubemesh(rings):
    n = len(rings[0])
    V = np.concatenate(rings + [[np.mean(rings[0], 0)], [np.mean(rings[-1], 0)]])
    F = []
    for k in range(len(rings) - 1):
        F += [[k * n + j, k * n + (j + 1) % n, (k + 1) * n + (j + 1) % n, (k + 1) * n + j] for j in range(n)]
    c0, c1 = len(V) - 2, len(V) - 1
    F += [[c0, (j + 1) % n, j] for j in range(n)] + [
        [c1, (len(rings) - 1) * n + j, (len(rings) - 1) * n + (j + 1) % n] for j in range(n)
    ]
    return V, F


def sweep(path, rad, upv, squash=1.0):
    path = np.array(path)
    t = np.gradient(path, axis=0)
    t /= np.linalg.norm(t, axis=1, keepdims=True)
    R = []
    for p, tt, r in zip(path, t, rad):
        u = upv - tt * (upv @ tt)
        u /= np.linalg.norm(u)
        s = np.cross(tt, u)
        R.append(p + np.outer(np.cos(an[::3]) * r, s) + np.outer(np.sin(an[::3]) * r * squash, u))
    return R


def fuse(parts, vox, nq, name):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    V = []
    F = []
    n = 0
    for v, f in parts:
        V.append(v)
        F += [[int(i) + n for i in x] for x in f]
        n += len(v)
    V = np.concatenate(V)
    me = bpy.data.meshes.new(name)
    me.from_pydata((V * 10).tolist(), [], F)
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    bpy.context.view_layer.objects.active = o
    o.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.object.mode_set(mode="OBJECT")
    me.remesh_voxel_size = vox * 10
    me.remesh_voxel_adaptivity = 0
    bpy.ops.object.voxel_remesh()
    m = o.modifiers.new("s", "SMOOTH")
    m.factor = 0.5
    m.iterations = 14
    bpy.ops.object.modifier_apply(modifier="s")
    print(name, "voxel", len(o.data.polygons))
    r = bpy.ops.object.quadriflow_remesh(
        target_faces=nq, use_preserve_sharp=False, use_preserve_boundary=False, smooth_normals=False, seed=3
    )
    o = bpy.context.view_layer.objects.active
    me = o.data
    V = np.zeros(len(me.vertices) * 3)
    me.vertices.foreach_get("co", V)
    V = V.reshape(-1, 3) / 10
    F = [list(p.vertices) for p in me.polygons]
    print(name, "quads", len(F), r)
    return V, F


def shirt():
    ys = np.arange(0.765, 1.585, 0.012)
    rings = []
    sel = arm < 0.45
    prev = None
    R = []
    C = []
    for y in ys:
        c = np.array([0, np.interp(y, [0.8, 1.0, 1.2, 1.4, 1.55], [0.0, -0.005, 0.0, 0.0, 0.005])])
        r = slice_ring(y, sel, c)
        R.append(r)
        C.append(c)
    R = np.array(R)
    for i in range(NA):
        m = np.isnan(R[:, i])
        R[m, i] = np.interp(ys[m], ys[~m], R[~m, i]) if m.any() else R[m, i]
    ic = np.argmin(abs(ys - 1.30))
    for k in range(len(ys)):
        if ys[k] < 1.30:
            R[k] = np.maximum(R[k], R[ic] * np.interp(ys[k], [0.76, 1.0, 1.3], [1.0, 0.98, 1.0]))
    e = np.interp(
        ys, [0.76, 1.0, 1.25, 1.36, 1.43, 1.5, 1.58], [0.030, 0.034, 0.030, 0.020, 0.009, 0.006, 0.006]
    )
    R = gf(gf(R, 2.0, axis=1, mode="wrap"), 1.4, axis=0) + e[:, None]
    rings = [
        np.stack([c[0] + r * np.cos(an), np.full(NA, y), c[1] + r * np.sin(an)], 1)
        for r, c, y in zip(R, C, ys)
    ]
    parts = [tubemesh(rings)]
    for s in "lr":
        a, b, c = hd[f"upperarm_{s}"], hd[f"lowerarm_{s}"], hd[f"hand_{s}"]
        u = (b - a) / np.linalg.norm(b - a)
        f = (c - b) / np.linalg.norm(c - b)
        from scipy.interpolate import CubicSpline

        k = np.array(
            [
                a - 0.02 * u + [0, -0.0, 0],
                a + 0.06 * u,
                a + 0.16 * u,
                b - 0.045 * u,
                b + 0.0 * u + 0.004 * (u - f),
                b + 0.05 * f,
                b + 0.10 * f,
                b + 0.16 * f,
            ]
        )
        t = np.r_[0, np.cumsum(np.linalg.norm(np.diff(k, axis=0), axis=1))]
        T = np.linspace(0, t[-1], 34)
        pth = CubicSpline(t, k)(T)
        rad = np.interp(T, [0, 0.06, 0.14, 0.24, 0.31, 0.45], [0.094, 0.089, 0.078, 0.069, 0.062, 0.055])
        upv = np.array([0, 1.0, 0])
        ra = np.interp(T, [0, 0.1, 0.25, 0.45], [0.055, 0.054, 0.048, 0.045])
        tt = np.gradient(pth, axis=0)
        tt /= np.linalg.norm(tt, axis=1, keepdims=True)
        uu = upv - tt * (tt @ upv)[:, None]
        uu /= np.linalg.norm(uu, axis=1, keepdims=True)
        pth = pth - uu * (rad - ra - 0.007).clip(0)[:, None]
        parts.append(tubemesh(sweep(pth, rad, upv)))
    return fuse(parts, 0.007, 34000, "shirt")


def trousers():
    ys = np.arange(0.800, 1.05, 0.010)
    sel = arm < 0.45
    R = []
    C = []
    for y in ys:
        c = np.array([0.0, 0.0])
        R.append(slice_ring(y, sel, c))
    R = np.array(R)
    ih = np.argmin(abs(ys - 0.93))
    for i in range(NA):
        m = np.isnan(R[:, i])
        R[m, i] = np.interp(ys[m], ys[~m], R[~m, i])
    e = np.interp(ys, [0.8, 0.93, 0.99, 1.02, 1.06], [0.016, 0.017, 0.012, 0.004, 0.003])
    R = gf(gf(R, 1.5, axis=1, mode="wrap"), 1.0, axis=0) + e[:, None]
    rings = [np.stack([r * np.cos(an), np.full(NA, y), r * np.sin(an)], 1) for r, y in zip(R, ys)]
    parts = [tubemesh(rings)]
    for s in "lr":
        sg = -1 if s == "l" else 1
        h, k, a = hd[f"thigh_{s}"], hd[f"calf_{s}"], hd[f"foot_{s}"]
        rr = []
        leg = A[:, [bi[f"thigh_{s}"], bi[f"calf_{s}"], bi[f"foot_{s}"]]].sum(1)
        for y in np.arange(0.02, 0.875, 0.014):
            v = P[isb & (leg > 0.5) & (np.sign(P[:, 0]) == sg) & (abs(P[:, 1] - max(y, 0.09)) < 0.022)][
                :, [0, 2]
            ]
            c = (v.min(0) + v.max(0)) / 2
            q = v[ConvexHull(v).vertices] - c
            r = np.array([np.max(q @ np.array([np.cos(t), np.sin(t)])) for t in an])
            r = gf(r, 5, mode="wrap")
            tgt = np.interp(
                y, [0.0, 0.10, 0.30, 0.50, 0.70, 0.86], [0.066, 0.066, 0.071, 0.077, 0.094, 0.102]
            )
            r = np.maximum(
                r + np.interp(y, [0, 0.5, 0.8, 0.87], [0.010, 0.014, 0.016, 0.012]),
                tgt * np.interp(y, [0.6, 0.86], [1, 0.95]),
            )
            c = c + np.array([0, 0.012 if y < 0.45 else 0]) * (1 - y / 0.45 if y < 0.45 else 0)
            rr.append(np.stack([c[0] + r * np.cos(an), np.full(NA, y), c[1] + r * np.sin(an)], 1))
        parts.append(tubemesh(rr))
    return fuse(parts, 0.007, 27000, "trousers")


if __name__ == "__main__":
    out = {}
    out["shirt"] = shirt()
    out["trousers"] = trousers()
    pickle.dump(dict(out, bodyT=Bt), open(W + "garment_rest.pkl", "wb"))
    from PIL import Image
