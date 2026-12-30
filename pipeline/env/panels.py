"""Clean light for the large flat surfaces. Irradiance changes slowly across a wall, so instead of a noisy estimate in each of four
million lightmap texels, a few hundred thousand points a few centimetres apart get many samples each. Usage:
  panels.py bake <spp> [names]   sample prep.blend -> build/bake/panel_<name>.npz
apply() then writes them over the matching lightmap texels at export."""

import sys, time
from bake import *
from mathutils.bvhtree import BVHTree

# name: (origin, u axis, v axis, u length, v length, spacing, height the search ray starts above the plane, deepest accepted hit below it)
PANELS = {
    "floor": ((-5.5, 0, 0), (1, 0, 0), (0, 0, 1), 11, 7, 0.035, 0.055, 0.03),
    "ceiling": ((-5.5, 2.9, 0.2), (0, 0, 1), (1, 0, 0), 6.8, 11, 0.05, 0.02, 0.02),
    "wall_l": ((-5.5, 0, 7), (0, 0, -1), (0, 1, 0), 7, 2.9, 0.04, 0.075, 0.02),
    "wall_r": ((5.5, 0, 0), (0, 0, 1), (0, 1, 0), 7, 2.9, 0.04, 0.05, 0.02),
    "wall_b": ((5.5, 0, 7), (-1, 0, 0), (0, 1, 0), 11, 2.9, 0.04, 0.055, 0.02),
    "wall_f": ((-5.5, 0, 0), (1, 0, 0), (0, 1, 0), 11, 2.9, 0.05, 0.05, 0.02),
    "kitchen": ((5.5, 0, 6.4), (-1, 0, 0), (0, 1, 0), 4.3, 2.9, 0.035, 0.05, 0.03),
    "kitchen_u": ((5.5, 1.6, 6.65), (-1, 0, 0), (0, 1, 0), 4.3, 1.0, 0.035, 0.05, 0.03),
    "cab_side": ((1.2, 0, 6.38), (0, 0, 1), (0, 1, 0), 0.62, 2.9, 0.035, -0.05, 0.03),
    "isl_top": ((2.0, 0.92, 5.075), (1, 0, 0), (0, 0, -1), 2.6, 0.95, 0.025, 0.03, 0.01),
    "isl_b": ((2.0, 0, 5.075), (1, 0, 0), (0, 1, 0), 2.6, 0.92, 0.025, 0.03, 0.02),
    "isl_f": ((4.6, 0, 4.425), (-1, 0, 0), (0, 1, 0), 2.6, 0.92, 0.025, 0.03, 0.02),
    "isl_l": ((2.0, 0, 4.125), (0, 0, 1), (0, 1, 0), 0.95, 0.92, 0.025, -0.03, 0.01),
    "isl_r": ((4.6, 0, 5.075), (0, 0, -1), (0, 1, 0), 0.95, 0.92, 0.025, -0.03, 0.01),
    "credenza": ((0.45, 0.24, 6.56), (-1, 0, 0), (0, 1, 0), 3.2, 0.42, 0.025, 0.03, 0.03),
    "cred_top": ((-2.75, 0.66, 7.0), (1, 0, 0), (0, 0, -1), 3.2, 0.44, 0.025, 0.01, 0.01),
    "hearth": ((-5.02, 0, 6.0), (0, 0, -1), (0, 1, 0), 4.45, 0.40, 0.03, 0.03, 0.02),
    "hearth_t": ((-5.5, 0.4, 6.0), (0, 0, -1), (-1, 0, 0), 4.45, -0.48, 0.03, 0.01, 0.01),
    "facade": ((7.0, -0.06, -0.25), (-1, 0, 0), (0, 1, 0), 14, 3.48, 0.04, 0.28, 0.05),
    "terrace": ((-7, -0.02, -0.25), (1, 0, 0), (0, 0, -1), 14, 2.75, 0.04, 0.05, 0.02),
    "soffit": ((-3.75, 2.9, -1.1), (0, 0, 1), (1, 0, 0), 0.85, 7.2, 0.03, 0.03, 0.03),
    "floor_f": (
        (-5.5, 0, 0),
        (1, 0, 0),
        (0, 0, 1),
        11,
        7,
        0.012,
        0.055,
        0.03,
    ),  # fine pass, only within FEET metres of anything standing on the floor
}
FEET = 0.20
N3 = lambda a: np.array(a, np.float64)


def frame(n):
    o, u, v, lu, lv, s, h, d = PANELS[n]
    o, u, v = N3(o), N3(u), N3(v)
    if lv < 0:
        v, lv = -v, -lv
    nr = {
        "floor": (0, 1, 0),
        "floor_f": (0, 1, 0),
        "ceiling": (0, -1, 0),
        "wall_l": (1, 0, 0),
        "wall_r": (-1, 0, 0),
        "wall_b": (0, 0, -1),
        "wall_f": (0, 0, 1),
        "kitchen": (0, 0, -1),
        "kitchen_u": (0, 0, -1),
        "cab_side": (-1, 0, 0),
        "isl_top": (0, 1, 0),
        "isl_b": (0, 0, 1),
        "isl_f": (0, 0, -1),
        "isl_l": (-1, 0, 0),
        "isl_r": (1, 0, 0),
        "credenza": (0, 0, -1),
        "cred_top": (0, 1, 0),
        "hearth": (1, 0, 0),
        "hearth_t": (0, 1, 0),
        "facade": (0, 0, -1),
        "terrace": (0, 1, 0),
        "soffit": (0, -1, 0),
    }[n]
    nu, nv = int(math.ceil(lu / s)), int(math.ceil(lv / s))
    return o, u, v, lu / nu, lv / nv, nu, nv, abs(h), d, N3(nr)


def bake(spp, names):
    openp(4, spp)
    sc = bpy.context.scene
    sc.cycles.use_adaptive_sampling = False
    V = []
    F = []
    off = 0
    for ob in ("LM_interior", "LM_exterior", "V_pot", "V_soft"):
        o = bpy.data.objects[ob]
        me = o.data
        c = np.empty(len(me.vertices) * 3, np.float32)
        me.vertices.foreach_get("co", c)
        V.append(c.reshape(-1, 3))
        F += [tuple(i + off for i in p.vertices) for p in me.polygons]
        off += len(me.vertices)
    T = BVHTree.FromPolygons(np.concatenate(V).tolist(), F)
    P3 = []
    info = []
    B3 = lambda q: Vector((q[0], -q[2], q[1]))
    for n in names:
        o, u, v, su, sv, nu, nv, h, d, nr = frame(n)
        H = np.full((nv, nu), np.nan, np.float32)
        nb = B3(nr)
        near = np.full((nv, nu), FEET, np.float32)
        T2 = None
        if n.endswith("_f"):
            VV = np.concatenate(V)
            X = [(VV[list(f)], f) for f in F]
            T2 = BVHTree.FromPolygons(
                VV.tolist(),
                [
                    f
                    for c, f in X
                    if c[:, 2].min() < 0.25
                    and c[:, 2].max() > 0.012
                    and abs(c[:, 0]).max() < 5.3
                    and -6.85 < c[:, 1].min()
                    and c[:, 1].max() < -0.12
                ],
            )
        for j in range(nv):
            for i in range(nu):
                a = o + u * (i + 0.5) * su + v * (j + 0.5) * sv
                if T2:
                    c = T2.find_nearest(B3(a + nr * 0.02), FEET)
                    if c[0] is None:
                        continue
                    near[j, i] = c[3]
                hit = T.ray_cast(B3(a + nr * h), -nb, h + d)
                if hit[0] is not None and hit[1].dot(nb) > 0.9:
                    H[j, i] = h - hit[3]
        k = np.argwhere(np.isfinite(H))
        info.append((n, H, k, near))
        print(n, H.shape, "valid", round(len(k) / H.size, 2), flush=True)
        for j, i in k:
            a = o + u * (i + 0.5) * su + v * (j + 0.5) * sv + nr * (H[j, i] + 0.0012)
            q = [a + u * 0.3 * su * c + v * 0.3 * sv * s for c, s in ((1, 0), (-0.5, 0.866), (-0.5, -0.866))]
            if np.cross(u, v).dot(nr) < 0:
                q = q[::-1]
            P3 += [tuple(B3(x)) for x in q]
    m = len(P3) // 3
    me = bpy.data.meshes.new("pp")
    me.from_pydata(P3, [], [(3 * i, 3 * i + 1, 3 * i + 2) for i in range(m)])
    ob = bpy.data.objects.new("pp", me)
    sc.collection.objects.link(ob)
    mt = bpy.data.materials.new("pp")
    mt.use_nodes = True
    me.materials.append(mt)
    for k in (
        "visible_camera",
        "visible_diffuse",
        "visible_glossy",
        "visible_transmission",
        "visible_volume_scatter",
        "visible_shadow",
    ):
        setattr(ob, k, False)
    res = {}
    for p, sun, sky, fl in PASSES:
        t = time.time()
        relight(sun, sky)
        a = me.color_attributes.new("b", "FLOAT_COLOR", "POINT")
        me.color_attributes.active_color = a
        solo(ob)
        bpy.ops.object.bake(type="DIFFUSE", pass_filter=fl, target="VERTEX_COLORS")
        c = np.empty(m * 12, np.float32)
        me.color_attributes["b"].data.foreach_get("color", c)
        res[p] = c.reshape(m, 3, 4)[..., :3].mean(1)
        me.color_attributes.remove(me.color_attributes["b"])
        print("panels", p, m, "points", round(time.time() - t), "s", res[p].mean(0).round(3), flush=True)
    i0 = 0
    for n, H, k, near in info:
        r = {"H": H, "near": near}
        for p in res:
            g = np.full((*H.shape, 3), np.nan, np.float32)
            g[k[:, 0], k[:, 1]] = res[p][i0 : i0 + len(k)]
            r[p] = g
        i0 += len(k)
        np.savez(OUT + f"panel_{n}.npz", **r)


def smooth(E, H, sig=4.0):
    """Edge-aware averaging inside one surface. The guide is itself a small masked blur, so a single unlucky sample cannot protect
    itself; neighbours at another height or across a real change of light (a contact shadow) do not contribute.
    """
    from scipy import ndimage as nd

    h = np.nan_to_num(H, nan=-9)
    ok = np.isfinite(H) & (np.nan_to_num(E).sum(-1) > 1e-5)
    E = np.nan_to_num(E)
    lum = E.sum(-1)
    lev = [np.round(h / 0.004) == k for k in np.unique(np.round(h[ok] / 0.004))]

    def blur(x, m, s):
        w = nd.gaussian_filter(m.astype(np.float32), s, mode="constant")
        return nd.gaussian_filter(
            np.where(m if x.ndim == 2 else m[..., None], x, 0), (s, s) + (0,) * (x.ndim - 2), mode="constant"
        ) / np.maximum(w if x.ndim == 2 else w[..., None], 1e-6)

    for l in lev:  # points sealed inside a joint or pressed against a neighbour
        ok &= ~(l & (lum < 0.35 * blur(lum, ok & l, 2.5)))
    G = np.zeros_like(lum)
    for l in lev:
        g = blur(lum, ok & l, 1.6)
        G = np.where(l, g, G)
    G = np.log(G + 1e-3)
    R_ = int(2.2 * sig)
    A = np.zeros_like(E)
    W = np.zeros(H.shape, np.float32)
    P_ = lambda a, c: np.pad(a, ((R_, R_), (R_, R_)) + ((0, 0),) * (a.ndim - 2), constant_values=c)
    e, k, g, hh = P_(E, 0), P_(ok, False), P_(G, 0), P_(h, 99)
    n, m = H.shape
    for dy in range(-R_, R_ + 1):
        for dx in range(-R_, R_ + 1):
            d2 = dx * dx + dy * dy
            if d2 > R_ * R_:
                continue
            q = (slice(R_ + dy, R_ + dy + n), slice(R_ + dx, R_ + dx + m))
            w = (
                k[q]
                * math.exp(-d2 / (2 * sig * sig))
                * np.exp(-(((g[q] - G) / 0.13) ** 2))
                * (np.abs(hh[q] - h) < 0.004)
            )
            W += w
            A += e[q] * w[..., None]
    return np.where(W[..., None] > 0, A / np.maximum(W, 1e-9)[..., None], E), ok & (W > 0)


def apply(e, px, pos, nr):
    """Overwrite lightmap texels (flat index px, runtime position and normal) that lie on a sampled panel."""
    f = e.reshape(-1, 3)
    tot = 0
    for n in PANELS:
        p = OUT + f"panel_{n}.npz"
        if not os.path.exists(p):
            continue
        z = np.load(p)
        H = z["H"]
        fine = n.endswith("_f")
        E, ok = smooth((z["sky"] + z["sun"]) * math.pi, H, 1.5 if fine else 4.0)
        o, u, v, su, sv, nu, nv, h, d, nm = frame(n)
        if fine:
            from scipy import ndimage as nd

            edge = nd.distance_transform_edt(nd.binary_fill_holes(np.isfinite(H)))
        s = (nr @ nm) > 0.93
        q = pos[s] - o
        a, b, c = q @ u / su - 0.5, q @ v / sv - 0.5, q @ nm
        m = (a > -1) & (a < nu) & (b > -1) & (b < nv) & (c < h) & (c > -d)
        ix = np.where(s)[0][m]
        a, b, c = a[m], b[m], c[m]
        i0, j0 = np.floor(a).astype(int), np.floor(b).astype(int)
        A = np.zeros((len(ix), 3))
        W = np.zeros(len(ix))
        for dj in range(-1, 3):
            for di in range(-1, 3):
                i, j = i0 + di, j0 + dj
                g = (i >= 0) & (i < nu) & (j >= 0) & (j < nv)
                i, j = np.clip(i, 0, nu - 1), np.clip(j, 0, nv - 1)
                D = np.hypot(i - a, j - b)
                w = (
                    np.clip(1.75 - D, 0, None) ** 2
                    * g
                    * ok[j, i]
                    * (np.abs(np.nan_to_num(H[j, i], nan=99) - c) < 0.004)
                )
                A += E[j, i] * w[:, None]
                W += w
        g = W > 0.05
        new = A[g] / W[g][:, None]
        t = px[ix[g]]
        if fine:
            k = np.clip(edge[np.clip(j0[g], 0, nv - 1), np.clip(i0[g], 0, nu - 1)] * su / 0.06, 0, 1)[:, None]
            new = f[t] * (1 - k) + new * k  # fade into the coarse pass
        f[t] = new
        tot += g.sum()
    print("panel texels", tot, "of", len(px))
    return f.reshape(e.shape)


if __name__ == "__main__" and sys.argv[1] == "bake":
    bake(int(sys.argv[2]), sys.argv[3].split(",") if len(sys.argv) > 3 else list(PANELS))
