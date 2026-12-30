"""prep.blend + build/bake/*.npy -> web/assets/env.pbin, turf.pbin, light.pbin, env.json, texture layers."""

import os

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
import sys, json, struct, time
from look import *
import numpy as np
from PIL import Image
from scipy import ndimage as nd

B = ROOT + "/build/"
K = B + "bake/"
W = ROOT + "/web/assets/"


def pbin(path, meta, st):
    off = 0
    hd = {}
    bl = []
    ty = {"float32": "f32", "uint32": "u32", "uint16": "u16", "uint8": "u8", "int16": "i16", "float16": "f16"}
    for k, a in st.items():
        a = np.ascontiguousarray(a)
        off = (off + 15) // 16 * 16
        hd[k] = dict(
            type=ty[a.dtype.name], n=int(a.shape[1]) if a.ndim > 1 else 1, count=int(a.shape[0]), offset=off
        )
        bl.append((off, a))
        off += a.nbytes
    j = json.dumps(dict(meta=meta, streams=hd)).encode()
    n = 8 + len(j)
    pad = (-n) % 16
    with open(path, "wb") as f:
        f.write(struct.pack("<II", 0x4E494250, len(j) + pad))
        f.write(j + b" " * pad)
        o0 = f.tell()
        for o, a in bl:
            f.seek(o0 + o)
            f.write(a.tobytes())
    print(os.path.basename(path), round(os.path.getsize(path) / 1e6, 1), "MB")


def rgb9e5(c):
    c = np.clip(np.nan_to_num(c), 0, 65408)
    m = c.max(-1)
    e = np.clip(np.floor(np.log2(np.maximum(m, 1e-9))) + 1 + 15, 0, 31)
    d = 2.0 ** (e - 24)
    mm = np.floor(m / d + 0.5)
    e = np.where(mm >= 512, e + 1, e)
    d = 2.0 ** (e - 24)
    q = np.minimum(np.floor(c / d[..., None] + 0.5), 511).astype(np.uint32)
    return q[..., 0] | (q[..., 1] << 9) | (q[..., 2] << 18) | (e.astype(np.uint32) << 27)


def octn(n):
    n = n / np.maximum(np.abs(n).sum(1, keepdims=True), 1e-9)
    x, y = n[:, 0].copy(), n[:, 1].copy()
    s = n[:, 2] < 0
    sx = np.where(x >= 0, 1, -1)
    sy = np.where(y >= 0, 1, -1)
    x2 = np.where(s, (1 - np.abs(y)) * sx, x)
    y2 = np.where(s, (1 - np.abs(x)) * sy, y)
    return (np.clip(np.stack([x2, y2], 1), -1, 1) * 32767).round().astype(np.int16)


# ---- materials
mats = []
mid = {}
L2, L1 = [], []


def img(p, px, ch):
    if p.endswith(".exr"):
        im = bpy.data.images.load(p, check_existing=False)
        w, h = im.size
        a = np.empty(w * h * 4, np.float32)
        im.pixels.foreach_get(a)
        a = np.clip(a.reshape(h, w, 4)[::-1], 0, 1)
        bpy.data.images.remove(im)
        im = Image.fromarray((a[..., :3] * 255 + 0.5).astype(np.uint8))
    else:
        im = Image.open(p)
    if im.mode in ("I;16", "I"):
        im = Image.fromarray((np.asarray(im, np.float32) / 257).astype(np.uint8))
    return np.asarray(im.convert(ch).resize((px, px), Image.LANCZOS))


def layer(name, px, A, N):
    L = L2 if px == 2048 else L1
    Image.fromarray(A).save(W + f"tex/{name}_a.webp", quality=90, method=2, exact=True)
    Image.fromarray(N).save(W + f"tex/{name}_n.webp", quality=93, method=2)
    L.append(name)
    return (0 if px == 2048 else 1), len(L) - 1


TW = {
    "searsia_lucida": 1,
    "grass_medium_02": 1,
    "wild_rooibos_bush": 1,
    "leipoldtia_schultzei": 1,
    "potted_plant_02_leaves": 1,
}


def material(n):
    n = {"Bar Chair": "bar_chair_round_01"}.get(n.split(".")[0], n.split(".")[0])
    if n in mid:
        return mid[n]
    d = dict(name=n, tex=-1, layer=0, scale=1.0, color=[1, 1, 1], rough=1.0, metal=0.0, type=0, alpha=0)
    if n in MATS:
        px = MATS[n]["px"]
        L = L2 if px == 2048 else L1
        L.append(n)
        d.update(
            tex=0 if px == 2048 else 1,
            layer=len(L) - 1,
            scale=1 / MATS[n]["m"],
            type=1 if n.startswith("linen") or n == "rug" else 3 if n == "lawn" else 0,
        )
    elif n in FLAT:
        c, r, m = FLAT[n]
        d.update(color=list(c), rough=r, metal=m)
    elif n == "leaf":
        d.update(rough=0.42, type=2)
    elif n == "glass":
        d.update(type=9)
    elif n == "coffee":
        d.update(color=[0.016, 0.007, 0.003], rough=0.08)
    else:
        import glob

        M = B + "models/"
        q = n
        f = []
        while q and not f:
            f = glob.glob(M + f"*/textures/{q}_diff_1k.*") or glob.glob(M + f"*/textures/{q}_1k.*")
            q0 = q
            q = "_".join(q.split("_")[:-1])
        if not f:
            print("NO TEXTURE", n)
            d["color"] = [0.3, 0.3, 0.3]
        else:
            g = lambda k: (glob.glob(os.path.dirname(f[0]) + f"/{q0}_{k}_1k.*") + [None])[0]
            key = "ph_" + q0
            if key not in L1:
                A = img(f[0], 1024, "RGB")
                al = g("alpha") or g("mask")
                al = img(al, 1024, "L") if al else np.full((1024, 1024), 255, np.uint8)
                if al.min() < 128:  # grow colour under the cut-out so mips do not pull in the background
                    i = nd.distance_transform_edt(al < 100, return_distances=False, return_indices=True)
                    A = A[i[0], i[1]]
                nf = g("nor_gl")
                rf = g("rough") or g("roughness")
                arm = g("arm")
                nm = img(nf, 1024, "RGB") if nf else np.full((1024, 1024, 3), 128, np.uint8)
                r = (
                    img(rf, 1024, "L")
                    if rf
                    else img(arm, 1024, "RGB")[..., 1] if arm else np.full((1024, 1024), 150, np.uint8)
                )
                layer(key, 1024, np.dstack([A, al]), np.dstack([nm[..., :2], r]))
            d.update(
                tex=1,
                layer=L1.index(key),
                scale=1.0,
                alpha=1 if (g("alpha") or g("mask")) else 0,
                type=2 if q0 in TW else 0,
                metal=0.0,
            )
            if "chair" in q0 and "outdoor" in q0:
                d["rough"] = 1.0
    mid[n] = len(mats)
    mats.append(d)
    return mid[n]


# ---- geometry
P0, N0, U0, X0, T0, W0, I0 = [], [], [], [], [], [], []
nv = 0
draws = []


def q8(a):
    return (np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8)


def emit(o, group, kind, extra=None):
    """kind lm: extra word is unorm16x2 lightmap uv. kind v: extra word is rgb9e5 baked irradiance."""
    global nv
    me = o.data
    me.calc_loop_triangles()
    nl = len(me.loops)
    lt = np.empty(len(me.loop_triangles) * 3, np.int32)
    me.loop_triangles.foreach_get("loops", lt)
    mi = np.empty(len(me.loop_triangles), np.int32)
    me.loop_triangles.foreach_get("material_index", mi)
    vi = np.empty(nl, np.int32)
    me.loops.foreach_get("vertex_index", vi)
    co = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", co)
    M = np.array(o.matrix_world, np.float32)
    co = co.reshape(-1, 3) @ M[:3, :3].T + M[:3, 3]
    no = np.empty(nl * 3, np.float32)
    me.corner_normals.foreach_get("vector", no)
    no = no.reshape(-1, 3) @ np.linalg.inv(M[:3, :3])
    no /= np.maximum(np.linalg.norm(no, axis=1, keepdims=True), 1e-9)
    uv = np.zeros((nl, 2), np.float32)
    if me.uv_layers:
        a = np.empty(nl * 2, np.float32)
        me.uv_layers[0].data.foreach_get("uv", a)
        uv = a.reshape(-1, 2)

    def attr(n, df):
        a = me.color_attributes.get(n) or me.attributes.get(n)
        if not a:
            return np.tile(np.array(df, np.float32), (nl, 1))
        c = np.empty(len(a.data) * 4, np.float32)
        a.data.foreach_get("color", c)
        c = c.reshape(-1, 4)
        return c[vi] if a.domain == "POINT" else c

    ti = attr("tint", (1, 1, 1, 1))
    wi = attr("wind", (0, 0, 0, 0))
    if o.name in ("V_plants", "V_pot"):  # stems bend more the higher they are; indoor plant barely moves
        k = 0.10 if o.name == "V_plants" else 0.004
        h = np.clip(co[vi][:, 2] + 0.03, 0, 2.5)
        wi = np.zeros((nl, 4), np.float32)
        wi[:, 0] = np.clip(k * h**1.4, 0, 0.5)
        wi[:, 1] = (0.35 if o.name == "V_plants" else 0.02) * np.clip(h * 3, 0, 1)
    if kind == "lm":
        a = np.empty(nl * 2, np.float32)
        me.uv_layers["LM"].data.foreach_get("uv", a)
        x = (np.clip(a.reshape(-1, 2), 0, 1) * 65535 + 0.5).astype(np.uint32)
        ex = x[:, 0] | (x[:, 1] << 16)
    else:
        ex = rgb9e5(extra)[vi] if extra is not None else np.zeros(nl, np.uint32)
    leafy = o.name.startswith("V_olive_leaves") or o.name == "V_fallen"
    co = co[vi]
    pos = np.stack([co[:, 0], co[:, 2], -co[:, 1]], 1).astype(np.float32)
    nr = octn(np.stack([no[:, 0], no[:, 2], -no[:, 1]], 1))
    t8 = q8(np.sqrt(np.clip(ti[:, :3] * 0.5, 0, 1)))
    t8 = np.c_[t8, np.full(nl, 255, np.uint8)]
    w8 = q8(wi)
    key = np.empty(
        nl,
        dtype=[
            ("p", "<f4", 3),
            ("n", "<i2", 2),
            ("u", "<f4", 2),
            ("x", "<u4"),
            ("t", "u1", 4),
            ("w", "u1", 4),
        ],
    )
    key["p"] = pos
    key["n"] = nr
    key["u"] = uv.astype(np.float32)
    key["x"] = ex
    key["t"] = t8
    key["w"] = w8
    v = key.view(np.dtype((np.void, key.dtype.itemsize)))
    un, inv = np.unique(v, return_inverse=True)
    k = un.view(key.dtype)
    P0.append(k["p"].copy())
    N0.append(k["n"].copy())
    U0.append(k["u"].copy())
    X0.append(k["x"].copy())
    T0.append(k["t"].copy())
    W0.append(k["w"].copy())
    tri = inv.reshape(-1)[lt].reshape(-1, 3)
    gm = np.array([material(m.name if m else "paint_white") for m in me.materials], np.int32)[
        mi
    ]  # merge duplicated materials
    gone = [
        i for i, x in enumerate(mats) if x["name"].endswith("_glass")
    ]  # panes inside small scanned frames
    for m in np.unique(gm):
        if m in gone:
            continue
        ix = tri[gm == m].astype(np.uint32) + nv
        c = pos[lt.reshape(-1, 3)[gm == m].ravel()]
        draws.append(
            dict(
                group=group,
                mat=int(m),
                kind=kind,
                atlas={"LM_interior": 0, "LM_exterior": 1, "LM_lawn": 2, "V_soft": -3}.get(o.name, -1),
                first=int(sum(len(i) for i in I0) * 3),
                count=int(ix.size),
                lo=c.min(0).round(3).tolist(),
                hi=c.max(0).round(3).tolist(),
            )
        )
        I0.append(ix)
    nv += len(k)
    print(o.name, "verts", len(k), "tris", len(tri), flush=True)


def load(p):
    return np.load(K + p) if os.path.exists(K + p) else None


def fromsplats(o, co, ir):
    """Upholstery light read back from the trained splats, which come from full path-traced views and so are far less noisy than the
    per-vertex bake: irradiance = pi * radiance / albedo. Vertices no camera saw keep the bake, scaled by the median ratio.
    """
    f = B + "gs/rmain/model.gs"
    if not os.path.exists(f):
        return ir
    from scipy.spatial import cKDTree

    G = np.fromfile(f, np.float32, offset=16).reshape(-1, 38)
    P = np.stack([G[:, 0], -G[:, 2], G[:, 1]], 1)
    op = 1 / (1 + np.exp(-G[:, 10]))
    C = np.logaddexp(0, 20 * 0.28209479 * G[:, 11:14]) / 20
    lo, hi = co.min(0) - 0.05, co.max(0) + 0.05
    k = ((P > lo) & (P < hi)).all(1) & (op > 0.3)
    P, C, op = P[k], C[k], op[k]
    me = o.data
    mi = np.empty(len(me.polygons), np.int32)
    me.polygons.foreach_get("material_index", mi)
    lt = np.empty(len(me.polygons), np.int32)
    me.polygons.foreach_get("loop_total", lt)
    li = np.empty(len(me.loops), np.int32)
    me.loops.foreach_get("vertex_index", li)
    vm = np.full(len(co), -1)
    vm[li] = np.repeat(mi, lt)
    out = ir.copy()
    t = cKDTree(P)
    for s, m in enumerate(me.materials):
        q = m.name.split(".")[0] if m else ""
        if not q.startswith("linen"):
            continue
        v = np.where(vm == s)[0]
        if not len(v):
            continue
        wide = q != "linen"
        sg = 0.03 if wide else 0.022
        d, j = t.query(co[v], k=96 if wide else 64, distance_upper_bound=0.07 if wide else 0.05, workers=2)
        ok = j < len(P)
        w = np.where(ok, np.exp(-((np.where(ok, d, 0) / sg) ** 2)) * op[np.minimum(j, len(P) - 1)], 0)
        W0 = w.sum(1)
        E = (
            np.pi
            * (C[np.minimum(j, len(P) - 1)] * w[..., None]).sum(1)
            / np.maximum(W0, 1e-6)[:, None]
            / np.array(MATS[q]["level"])
        )
        g = W0 > 0.8
        r = np.median(E[g] / np.maximum(ir[v][g], 0.01), 0) if g.sum() > 50 else np.ones(3)
        a = np.clip((W0 - 0.3) / 0.8, 0, 1)[:, None]
        out[v] = a * E + (1 - a) * ir[v] * r
        print("splat light", q, len(v), "seen", round(float(g.mean()), 2), "ratio to bake", r.round(2))
    return out.astype(np.float32)


def geometry():
    D = bpy.data.objects
    for n in ("LM_interior", "LM_exterior", "LM_lawn"):
        emit(D[n], n[3:], "lm")
    for n in ("V_soft", "V_olive_wood", "V_olive_leaves", "V_fallen", "V_plants", "V_pot"):
        a, b = load(f"v_{n}_sky.npy"), load(f"v_{n}_sun.npy")
        if a is not None and (len(a) != len(D[n].data.vertices) or len(b) != len(a)):
            print("STALE LIGHT", n, "using a constant")
            a = b = None
        ir = (
            (a + b) * math.pi
            if a is not None and b is not None
            else np.full((len(D[n].data.vertices), 3), 1.0, np.float32)
        )
        if n in ("V_olive_leaves", "V_fallen"):  # denoise: neighbouring leaves share light
            from scipy.spatial import cKDTree

            co = np.empty(len(ir) * 3, np.float32)
            D[n].data.vertices.foreach_get("co", co)
            co = co.reshape(-1, 3)
            t = cKDTree(co)
            s = np.arange(0, len(co), 5)
            _, j = t.query(co[s], k=24)
            m = ir[j].mean(1)
            _, j = cKDTree(co[s]).query(co, k=4)
            ir = 0.35 * ir + 0.65 * m[j].mean(1)
        if n in (
            "V_plants",
            "V_pot",
        ):  # one-sided leaf normals leave the hidden face black; light reaches both faces of a thin leaf
            from scipy.spatial import cKDTree

            co = np.empty(len(ir) * 3, np.float32)
            D[n].data.vertices.foreach_get("co", co)
            co = co.reshape(-1, 3)
            s = np.random.default_rng(3).permutation(len(co))[: len(co) // 4]
            _, j = cKDTree(co[s]).query(co, k=32, distance_upper_bound=0.12)
            ok = j < len(s)
            m = (ir[s][np.minimum(j, len(s) - 1)] * ok[..., None]).sum(1) / np.maximum(ok.sum(1), 1)[:, None]
            print(n, "mean", ir.mean(0).round(3))
            ir = 0.25 * ir + 1.05 * m
        if n == "V_soft":  # the bake is noisy per vertex: average over 3 cm of the same surface
            from scipy.spatial import cKDTree

            me = D[n].data
            co = np.empty(len(ir) * 3, np.float32)
            me.vertices.foreach_get("co", co)
            co = co.reshape(-1, 3)
            no = np.empty(len(ir) * 3, np.float32)
            me.vertices.foreach_get("normal", no)
            no = no.reshape(-1, 3)
            d, j = cKDTree(co).query(co, k=56, distance_upper_bound=0.055, workers=2)
            ok = j < len(co)
            j = np.minimum(j, len(co) - 1)
            w = np.where(
                ok,
                np.exp(-((np.where(ok, d, 0) / 0.024) ** 2))
                * np.clip((no[j] * no[:, None]).sum(-1), 0, 1) ** 6,
                0,
            )
            w[:, 0] += 1e-4
            ir = ((ir[j] * w[..., None]).sum(1) / w.sum(1)[:, None]).astype(np.float32)
            print(n, "mean", ir.mean(0).round(3))
            ir = fromsplats(D[n], co, ir)
        emit(
            D[n],
            {
                "V_soft": "interior",
                "V_olive_wood": "olive",
                "V_olive_leaves": "olive",
                "V_fallen": "plants",
                "V_plants": "plants",
                "V_pot": "pot",
            }[n],
            "v",
            ir,
        )
    for g in ("door", "mug"):
        for o in bpy.data.collections[g].objects:
            emit(o, g, "v")
    for g in ("glass_fixed", "glass_door"):
        for o in bpy.data.collections[g].objects:
            emit(o, g, "v")
    pbin(
        W + "env.pbin",
        {},
        dict(
            pos=np.concatenate(P0),
            nrm=np.concatenate(N0),
            uv=np.concatenate(U0),
            ext=np.concatenate(X0),
            tint=np.concatenate(T0),
            wind=np.concatenate(W0),
            idx=np.concatenate(I0).ravel(),
        ),
    )
    V = []
    Nn = []
    T = []
    Wd = []
    I = []
    tl = []
    n = 0
    first = 0
    for o in sorted(bpy.data.collections["turf"].objects, key=lambda o: o.name):
        me = o.data
        me.calc_loop_triangles()
        c = np.empty(len(me.vertices) * 3, np.float32)
        me.vertices.foreach_get("co", c)
        c = c.reshape(-1, 3)
        nn = np.empty(len(me.vertices) * 3, np.float32)
        me.vertices.foreach_get("normal", nn)
        nn = nn.reshape(-1, 3)
        t = np.empty(len(me.vertices) * 4, np.float32)
        me.attributes["tint"].data.foreach_get("color", t)
        w = np.empty(len(me.vertices) * 4, np.float32)
        me.attributes["wind"].data.foreach_get("color", w)
        w = w.reshape(-1, 4)
        root = np.repeat(((c[0::7] + c[1::7]) / 2), 7, axis=0)
        w[:, 1:3] = (root[:, :2] * np.array([1, -1]) + 0.3) / 0.6
        V.append(np.stack([c[:, 0], c[:, 2], -c[:, 1]], 1))
        Nn.append(octn(np.stack([nn[:, 0], nn[:, 2], -nn[:, 1]], 1)))
        T.append(q8(np.sqrt(np.clip(t.reshape(-1, 4) * 0.5, 0, 1))))
        Wd.append(q8(w))
        ix = np.empty(len(me.loop_triangles) * 3, np.int32)
        me.loop_triangles.foreach_get("vertices", ix)
        I.append(ix.astype(np.uint32) + n)
        tl.append(dict(first=first, count=len(ix)))
        first += len(ix)
        n += len(c)
    pbin(
        W + "turf.pbin",
        dict(tiles=tl, inst=json.load(open(B + "turf.json"))),
        dict(
            pos=np.concatenate(V).astype(np.float32),
            nrm=np.concatenate(Nn),
            tint=np.concatenate(T),
            wind=np.concatenate(Wd),
            idx=np.concatenate(I),
        ),
    )


# ---- light
from denoise import denoise


def ggx_mips(e, n=6):
    """Prefilter an equirect radiance map for GGX; mip i has perceptual roughness i/(n-1)."""
    H, Wd = e.shape[:2]
    out = [e]
    r = np.random.default_rng(1)
    lum = e
    for i in range(1, n):
        h, w = max(H >> i, 12), max(Wd >> i, 24)
        a = (i / (n - 1)) ** 2
        y, x = np.mgrid[0:h, 0:w]
        th = (y + 0.5) / h * np.pi
        ph = (x + 0.5) / w * 2 * np.pi
        N = np.stack([np.sin(th) * np.sin(ph - np.pi), np.cos(th), -np.sin(th) * np.cos(ph - np.pi)], -1)
        S = 192
        u = (np.arange(S) + 0.5) / S
        v = (np.arange(S) * 0.61803398875) % 1
        ct = np.sqrt((1 - u) / (1 + (a * a - 1) * u))
        s = np.sqrt(1 - ct * ct)
        up = np.where(np.abs(N[..., 1:2]) < 0.95, [[[0, 1.0, 0]]], [[[1.0, 0, 0]]])
        T = np.cross(up, N)
        T /= np.linalg.norm(T, axis=-1, keepdims=True)
        Bt = np.cross(N, T)
        acc = np.zeros((h, w, 3))
        wt = np.zeros((h, w, 1))
        src = nd.uniform_filter(e, (max(1, (1 << i) // 2), max(1, (1 << i) // 2), 0), mode="nearest")
        for k in range(S):
            Hh = T * (s[k] * np.cos(6.2832 * v[k])) + Bt * (s[k] * np.sin(6.2832 * v[k])) + N * ct[k]
            Ld = 2 * ct[k] * Hh - N
            nl = np.clip(2 * ct[k] * ct[k] - 1, 0, 1)
            if nl <= 0:
                continue
            yy = np.clip((np.arccos(np.clip(Ld[..., 1], -1, 1)) / np.pi * H).astype(int), 0, H - 1)
            xx = (((np.arctan2(Ld[..., 0], -Ld[..., 2]) / (2 * np.pi) + 0.5) * Wd).astype(int)) % Wd
            acc += src[yy, xx] * nl
            wt += nl
        out.append((acc / wt).astype(np.float32))
    return out


def sh(e):  # irradiance SH L2 (cosine convolved), 9 rgb
    H, Wd = e.shape[-3:-1]
    y, x = np.mgrid[0:H, 0:Wd]
    th = (y + 0.5) / H * np.pi
    ph = (x + 0.5) / Wd * 2 * np.pi
    X, Y, Z = np.sin(th) * np.sin(ph - np.pi), np.cos(th), -np.sin(th) * np.cos(ph - np.pi)
    dw = np.sin(th) * (np.pi / H) * (2 * np.pi / Wd)
    b = np.stack(
        [
            0.282095 + 0 * X,
            0.488603 * Y,
            0.488603 * Z,
            0.488603 * X,
            1.092548 * X * Y,
            1.092548 * Y * Z,
            0.315392 * (3 * Z * Z - 1),
            1.092548 * X * Z,
            0.546274 * (X * X - Y * Y),
        ]
    )
    A = np.array([np.pi] + [2.094395] * 3 + [0.785398] * 5)
    return np.einsum("...hwc,khw,hw,k->...kc", np.minimum(e, 60), b, dw, A)


def worldfilter(a, res, e):
    b = open(W + "env.pbin", "rb").read()
    n = int.from_bytes(b[4:8], "little")
    j = json.loads(b[8 : 8 + n])["streams"]
    o = (8 + n + 15) & ~15
    S = lambda k, t: np.frombuffer(b, t, j[k]["n"] * j[k]["count"], o + j[k]["offset"]).reshape(
        j[k]["count"], j[k]["n"]
    )
    pos, nr, ext, idx = (
        S("pos", np.float32),
        S("nrm", np.int16) / 32767.0,
        S("ext", np.uint32)[:, 0],
        S("idx", np.uint32)[:, 0],
    )
    at = {"interior": 0, "exterior": 1, "lawn": 2}[a]
    t = np.concatenate(
        [
            idx[d["first"] : d["first"] + d["count"]]
            for d in json.load(open(W + "env.json"))["draws"]
            if d["kind"] == "lm" and d["atlas"] == at
        ]
    )
    z = 1 - np.abs(nr).sum(1)
    k = np.maximum(-z, 0)
    n3 = np.c_[nr[:, 0] + np.where(nr[:, 0] >= 0, -k, k), nr[:, 1] + np.where(nr[:, 1] >= 0, -k, k), z]
    n3 /= np.linalg.norm(n3, axis=1, keepdims=True)
    v = np.c_[pos[t], n3[t], (ext[t] & 65535) / 65535 * res, (ext[t] >> 16) / 65535 * res].astype(np.float32)
    f = B + "lmf"
    with open(f, "wb") as h:
        h.write(np.array([res, len(t) // 3], np.int32).tobytes())
        h.write(v.tobytes())
        h.write(e.astype(np.float32).tobytes())
    import subprocess

    subprocess.run([B + "lmfilter", f, f + "o", "3", f + "p"], check=True)
    r = open(f + "o", "rb").read()
    q = res * res * 12
    return (
        PT(np.frombuffer(r[:q], np.float32).reshape(res, res, 3).copy(), f + "p"),
        np.frombuffer(r[q:], np.uint8).reshape(res, res) > 0,
    )


def PT(e, f):
    import panels

    a = np.fromfile(f, np.dtype([("px", "<i4"), ("p", "<f4", 3), ("n", "<f4", 3)]))
    return panels.apply(e, a["px"], a["p"], a["n"])


def cached_mips(i, e):  # filtering takes minutes and only changes with the panorama
    c = K + f"refl_{i}_mips.npz"
    if not os.path.exists(c) or os.path.getmtime(c) < os.path.getmtime(K + f"refl_{i}.npy"):
        np.savez(c, *ggx_mips(np.minimum(e, 400)))
    z = np.load(c)
    return [z[k] for k in z.files]


def light():
    st = {}
    meta = dict(
        refl=[], probes={}, dist=json.load(open(K + "dist.json")) if os.path.exists(K + "dist.json") else []
    )
    for a, res in (("interior", 2048), ("exterior", 2048), ("lawn", 1024)):
        x, y = load(f"lm_{a}_sky.npy"), load(f"lm_{a}_sun.npy")
        if x is None or y is None:
            print("missing lm", a)
            st["lm_" + a] = np.full(res * res, rgb9e5(np.array([[2.0, 2.0, 2.0]]))[0], np.uint32)
            continue
        e = (x[..., :3] + y[..., :3]) * math.pi
        m = None
        if a != "lawn":
            e, m = worldfilter(a, res, e)
        else:
            e = np.maximum(denoise(e), 0)
            m = np.ones(e.shape[:2], bool)
        if (~m).any():
            i = nd.distance_transform_edt(~m, return_distances=False, return_indices=True)
            e = e[i[0], i[1]]
        st["lm_" + a] = rgb9e5(e).ravel()
        print("lm", a, "mean irradiance", e[m > 0].mean(0).round(2))
    from bake import REFL, GRID

    for i, p in enumerate(REFL):
        e = load(f"refl_{i}.npy")
        if e is None:
            continue
        for j, m in enumerate(cached_mips(i, e)):
            st[f"refl{i}_{j}"] = rgb9e5(m).ravel()
        meta["refl"].append(
            dict(
                pos=p,
                sizes=[
                    [max(e.shape[1] >> j, 24), max(e.shape[0] >> j, 12)] if j else [e.shape[1], e.shape[0]]
                    for j in range(6)
                ],
            )
        )
    for k, (o, d, n) in GRID.items():
        e = load(f"probe_{k}.npy")
        c = sh(e) if e is not None else np.zeros((np.prod(n), 9, 3)) + np.array([[1.0]] + [[0]] * 8) * 3
        meta["probes"][k] = dict(o=o, d=d, n=n)
        st["sh_" + k] = np.concatenate([c, np.zeros((*c.shape[:2], 1))], -1).astype(np.float32).reshape(-1, 4)
    s = load("sky.npy")
    if s is not None:
        st["sky"] = rgb9e5(s).ravel()
    for i in range(len(meta["dist"])):
        a = load(f"dist_{i}.npy")
        if a is not None:
            st[f"dist{i}"] = (
                (
                    np.sqrt(np.clip(np.nan_to_num(np.dstack([a[..., :3] / 4, a[..., 3] ** 2])), 0, 1)) * 255
                    + 0.5
                )
                .astype(np.uint8)
                .reshape(-1, 4)
            )  # square root of radiance/4, premultiplied; alpha linear
    pbin(W + "light.pbin", meta, st)


if __name__ == "__main__":
    os.makedirs(W + "tex", exist_ok=True)
    a = sys.argv[1]
    if a in ("geo", "all"):
        bpy.ops.wm.open_mainfile(filepath=B + "prep.blend")
        geometry()
        json.dump(
            dict(materials=mats, tex2048=L2, tex1024=L1, draws=draws, sun=list(SUN), sunE=list(SUN_E)),
            open(W + "env.json", "w"),
        )
    if a in ("light", "all"):
        light()
