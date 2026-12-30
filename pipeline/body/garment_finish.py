"""Tailoring on top of the simulated cloth. Every added vertex is a (triangle, barycentric, normal offset) sample of the
simulated sheet, so hems, seams, cuffs and buttons follow the drape in each simulated state and inherit its weights.
"""

from cloth import *
from bake import weld
import bpy

ss = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))
d = pickle.load(open(W + "stage0.pkl", "rb"))
hd = d["hd"]


class Sheet:
    def __init__(s, name):
        q = pickle.load(open(W + f"sim_{name}.pkl", "rb"))
        s.r, s.T, s.W = q["rest"], q["T"], q["W"]
        s.st = {k: q[k] for k in ("bind", "seat", "elb") if k in q}
        s.M = {k: q["M" + k] for k in ("seat", "elb") if "M" + k in q}
        s.g = Grid(s.r, s.T, 0.015)
        s.rn = vnormals(s.r, s.T)
        s.N = {k: vnormals(x, s.T) for k, x in s.st.items()}
        s.parts = []

    def loc(s, p):
        t, q, b = s.g.closest(np.asarray(p), 0.2)
        return t, b

    def ray(s, o, dr):
        t, i, b = s.g.ray(np.asarray(o, float), np.asarray(dr, float), 2.0)
        return i, b

    def put(s, name, loc, off, F, uv, slide=None):
        """off scalar normal offset (m); slide (n,3) extra world offset in bind orientation"""
        t, b = loc
        T = s.T[t]
        ok = np.asarray(t) >= 0
        assert ok.all(), (name, (~ok).sum())
        P = {}
        for k, x in s.st.items():
            n = (s.N[k][T] * b[..., None]).sum(1)
            n /= np.linalg.norm(n, axis=1, keepdims=True)
            P[k] = (x[T] * b[..., None]).sum(1) + n * np.asarray(off)[:, None]
            if slide is not None:
                fr = lambda X, N_: (lambda e: np.stack([e, np.cross(N_, e), N_], 2))(
                    (
                        lambda v: (lambda u: u / np.linalg.norm(u, axis=1, keepdims=True))(
                            v - N_ * (v * N_).sum(1, keepdims=True)
                        )
                    )(X[T[:, 1]] + X[T[:, 2]] - 2 * X[T[:, 0]])
                )
                nr = (s.rn[T] * b[..., None]).sum(1)
                nr /= np.linalg.norm(nr, axis=1, keepdims=True)
                P[k] = (
                    P[k] + np.einsum("vij,vkj,vk->vi", fr(x, n), np.swapaxes(fr(s.r, nr), 1, 2) * 1.0, slide)
                    if False
                    else P[k] + np.einsum("vij,vj->vi", fr(x, n), np.einsum("vji,vj->vi", fr(s.r, nr), slide))
                )
        s.parts.append(
            dict(
                name=name,
                off=np.asarray(off),
                n=n,
                P=P,
                W=(s.W[T] * b[..., None]).sum(1),
                F=np.asarray(F),
                uv=np.asarray(uv),
            )
        )

    def restp(s, loc):
        t, b = loc
        return (s.r[s.T[t]] * b[..., None]).sum(1), (s.rn[s.T[t]] * b[..., None]).sum(1)


def gridF(n, m, closed=False):
    return np.array(
        [
            [i * m + j, i * m + j + 1, ((i + 1) % n) * m + j + 1, ((i + 1) % n) * m + j]
            for i in range(n if closed else n - 1)
            for j in range(m - 1)
        ]
    )


def resample(p, step, closed=False):
    p = np.asarray(p)
    q = np.r_[p, p[:1]] if closed else p
    L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]
    n = max(int(round(L[-1] / step)), 3)
    t = np.linspace(0, L[-1], n + 1)
    t = t[:-1] if closed else t
    return np.stack([np.interp(t, L, q[:, k]) for k in range(3)], 1), t


def smoothloop(p, n, closed):
    for _ in range(n):
        a = np.roll(p, 1, 0)
        b = np.roll(p, -1, 0)
        q = 0.5 * p + 0.25 * (a + b)
        p = q if closed else np.r_[p[:1], q[1:-1], p[-1:]]
    return p


def edging(S, loop, prof, step, name, wob=0.0, noise=0.0, closed=True, uvs=1 / 0.27, seed=1, sm=2):
    """prof: list of (depth into the cloth, normal offset) mm, along the loop"""
    p, t = resample(S.r[loop], step, closed)
    p = smoothloop(p, sm, closed)
    tg = np.roll(p, -1, 0) - np.roll(p, 1, 0)
    if not closed:
        tg = np.gradient(p, axis=0)
    tg /= np.linalg.norm(tg, axis=1, keepdims=True)
    lc = S.loc(p)
    q, n = S.restp(lc)
    inn = np.cross(n, tg)
    inn /= np.linalg.norm(inn, axis=1, keepdims=True)
    t2, q2, _ = S.g.closest(p + inn * 0.008, 0.05)
    t3, q3, _ = S.g.closest(p - inn * 0.008, 0.05)
    if (
        np.linalg.norm(q2 - p - inn * 0.008, axis=1).mean()
        > np.linalg.norm(q3 - p + inn * 0.008, axis=1).mean()
    ):
        inn = -inn
    pr = np.array(prof, float) / 1000
    m = len(pr)
    nn = len(p)
    P = []
    off = []
    U = []
    w1 = native.perlin(p, 14.0, seed, 2)
    arc = np.r_[0, np.cumsum(np.linalg.norm(np.diff(pr, axis=0), axis=1))]
    ps = []
    for j, (a, o) in enumerate(pr):
        a_ = a + wob / 1000 * w1 * np.clip(abs(a) / 0.03, 0, 1.2)
        q_ = p + inn * max(a, 0) * 0 + inn * np.maximum(a_, 0.0)[:, None]
        ps.append(q_)
        nz = native.perlin(q_ * np.array([1, 1, 1.0]) + 0.3 * j * 0, 55.0, seed + 3, 2) + 0.6 * native.perlin(
            q_, 120.0, seed + 4
        )
        off.append(o + noise / 1000 * nz * np.clip(abs(o) / 0.003, 0, 1.2))
        U.append(np.stack([t * uvs, np.full(nn, arc[j] * uvs)], 1))
    # walk depth by projection in rest space
    L_ = [S.loc(x) for x in ps]
    tri_ = np.stack([a for a, b in L_], 1).ravel()
    bc = np.stack([b for a, b in L_], 1).reshape(-1, 3)
    off = np.stack(off, 1).ravel()
    U = np.stack(U, 1).reshape(-1, 2)
    # negative depth: pushed out past the edge
    sl = np.stack([np.minimum(a, 0) * inn for a, o in pr], 1).reshape(-1, 3)
    F = gridF(nn, m, closed)
    S.put(name, (tri_, bc), off, F, U, sl)
    S.edge = (p, inn)
    return p, inn


def stitches(S, p, inn, depth, top, name="thread", ln=0.0027, gap=0.0011, wd=0.00033, seed=1):
    """run of individual stitches `depth` mm in from an edge, each a small arched thread; `top` mm is the cloth surface there"""
    q, _ = resample(p + inn * depth / 1000, ln + gap, True)
    k = len(q)
    d = np.roll(q, -1, 0) - q
    d /= np.linalg.norm(d, axis=1, keepdims=True)
    rg_ = np.random.default_rng(seed)
    _, n = S.restp(S.loc(q))
    sd = np.cross(n, d)
    sd /= np.linalg.norm(sd, axis=1, keepdims=True)
    q = q + sd * rg_.normal(0, 0.00012, (k, 1))
    L = ln * rg_.uniform(0.88, 1.08, (k, 1))
    P = []
    off = []
    for u, z in ((0, -0.35), (0.18, 0.28), (0.82, 0.28), (1, -0.35)):
        for s_ in (-1, 1):
            P.append(q + d * L * u + sd * wd * s_)
            off.append(np.full(k, (top + z) / 1000))
    P = np.stack(P, 1).reshape(-1, 3)
    f = np.array([[0, 2, 3, 1], [2, 4, 5, 3], [4, 6, 7, 5]])
    F = (np.arange(k)[:, None, None] * 8 + f).reshape(-1, 4)
    lc = S.loc(P)
    S.put(name, lc, np.stack(off, 1).ravel(), F, np.zeros((len(P), 2)))


def contour(S, g, mask):
    """polyline(s) where g(rest)=0"""
    T = S.T
    seg = []
    gv = g
    r = S.r
    for t in T[(np.sign(gv[T]).min(1) < 0) & (np.sign(gv[T]).max(1) > 0) & mask[T].all(1)]:
        k = []
        for a, b in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0])):
            if gv[a] * gv[b] < 0:
                k.append((min(a, b), max(a, b)))
        if len(k) == 2:
            seg.append(k)
    nb = {}
    for a, b in seg:
        nb.setdefault(a, []).append(b)
        nb.setdefault(b, []).append(a)
    pos = lambda e: r[e[0]] + (r[e[1]] - r[e[0]]) * (gv[e[0]] / (gv[e[0]] - gv[e[1]]))
    out = []
    while nb:
        st = next((k for k, v in nb.items() if len(v) == 1), next(iter(nb)))
        path = [st]
        cur = st
        while cur in nb and nb[cur]:
            n = nb[cur].pop()
            nb[n].remove(cur) if cur in nb.get(n, []) else None
            if not nb[cur]:
                del nb[cur]
            path.append(n)
            cur = n
        nb.pop(cur, None)
        out.append(np.array([pos(e) for e in path]))
    return [o for o in out if len(o) > 8 and np.linalg.norm(np.diff(o, axis=0), axis=1).sum() > 0.04]


def seam(S, poly, name, half=4.6, h=0.75, step=0.007):
    p, t = resample(poly, step)
    p = smoothloop(p, 4, False)
    tg = np.gradient(p, axis=0)
    tg /= np.linalg.norm(tg, axis=1, keepdims=True)
    _, n = S.restp(S.loc(p))
    s = np.cross(n, tg)
    s /= np.linalg.norm(s, axis=1, keepdims=True)
    pr = (
        np.array(
            [
                (-half, -0.25),
                (-half + 0.5, h),
                (half - 1.8, h),
                (half - 1.2, h * 0.55),
                (half - 0.4, h * 0.5),
                (half, -0.25),
            ]
        )
        / 1000
    )
    pu = 1 + 0.45 * native.perlin(p, 70.0, 9)
    L_ = [S.loc(p + s * a) for a, o in pr]
    tri_ = np.stack([a for a, b in L_], 1).ravel()
    bc = np.stack([b for a, b in L_], 1).reshape(-1, 3)
    off = np.stack([o * np.where(o > 0, pu, 1) for a, o in pr], 1).ravel()
    U = np.stack([np.stack([np.full(len(p), (a + 0.01) / 0.27), t / 0.27], 1) for a, o in pr], 1).reshape(
        -1, 2
    )
    S.put(name, (tri_, bc), off, gridF(len(p), len(pr)), U)


def chart_uv(S, lab, seamfilter, axis):
    """angle based unwrap per chart, metric scale (uv 1 = 0.27 m), weave aligned with `axis(centroid)`"""
    T, r = S.T, S.r
    bpy.ops.wm.read_factory_settings(use_empty=True)
    me = bpy.data.meshes.new("c")
    me.from_pydata((r * 10).tolist(), [], T.tolist())
    o = bpy.data.objects.new("c", me)
    bpy.context.scene.collection.objects.link(o)
    ed = {}
    for f, t in enumerate(T.tolist()):
        for a, b in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0])):
            ed.setdefault((min(a, b), max(a, b)), []).append(f)
    for e in me.edges:
        k = (min(e.vertices), max(e.vertices))
        f = ed[k]
        if len(f) == 2 and lab[f[0]] != lab[f[1]] and seamfilter(r[list(k)].mean(0), lab[f[0]], lab[f[1]]):
            e.use_seam = True
    bpy.context.view_layer.objects.active = o
    o.select_set(True)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.unwrap(method="ANGLE_BASED", margin=0.0)
    bpy.ops.uv.minimize_stretch(iterations=20)
    bpy.ops.object.mode_set(mode="OBJECT")
    u = np.zeros(len(me.loops) * 2, "f4")
    me.uv_layers[0].data.foreach_get("uv", u)
    u = u.reshape(-1, 3, 2).astype(float)
    k = np.concatenate([T.reshape(-1, 1), np.round(u.reshape(-1, 2) * 1e6)], 1).astype(np.int64)
    _, c = np.unique(k, axis=0, return_inverse=True)
    c = c.reshape(-1, 3)
    g = sp.coo_matrix(
        (np.ones(2 * len(c)), (np.r_[c[:, 0], c[:, 0]], np.r_[c[:, 1], c[:, 2]])), (c.max() + 1,) * 2
    )
    ni, l = sp.csgraph.connected_components(g, False)
    fl = l[c[:, 0]]
    for i in range(ni):
        m = fl == i
        x, y = r[T[m]], u[m]
        e1, e2 = x[:, 1] - x[:, 0], x[:, 2] - x[:, 0]
        d1, d2 = y[:, 1] - y[:, 0], y[:, 2] - y[:, 0]
        a3 = np.linalg.norm(np.cross(e1, e2), axis=1).sum()
        de = d1[:, 0] * d2[:, 1] - d1[:, 1] * d2[:, 0]
        if de.sum() < 0:
            y = y * [-1, 1]
            d1, d2 = y[:, 1] - y[:, 0], y[:, 2] - y[:, 0]
            de = d1[:, 0] * d2[:, 1] - d1[:, 1] * d2[:, 0]
        s = np.sqrt(a3 / max(abs(de.sum()), 1e-12))
        de = np.where(abs(de) < 1e-14, 1e-14, de)
        Tu = (e1 * d2[:, 1:2] - e2 * d1[:, 1:2]) / de[:, None]
        Tv = (e2 * d1[:, :1] - e1 * d2[:, :1]) / de[:, None]
        ax = axis(x.mean((0, 1)), lab[m][0])
        w = np.linalg.norm(np.cross(e1, e2), axis=1)
        gu, gv = (Tu @ ax * w).sum(), (Tv @ ax * w).sum()
        a = np.arctan2(gu, gv)
        R_ = np.array([[np.cos(a), -np.sin(a)], [np.sin(a), np.cos(a)]])
        u[m] = (y @ R_.T) * s / 0.27 + np.array([0.31 * i, 0.17 * i])
    print("charts", ni)
    return u


def button(S, p, dr, name="button", R=0.0055):
    t, b = S.ray([p], [dr])
    q, n = S.restp((t, b))
    q, n = q[0], n[0] / np.linalg.norm(n[0])
    up = np.array([0, 1.0, 0])
    y = up - n * (up @ n)
    y /= np.linalg.norm(y)
    x = np.cross(y, n)
    A = np.linspace(0, 2 * np.pi, 25)[:-1]
    pr = [
        (0.0, 2.6),
        (0.50, 2.6),
        (0.60, 2.75),
        (0.72, 3.3),
        (0.90, 3.45),
        (1.0, 3.0),
        (1.0, 1.9),
        (0.90, 1.3),
    ]
    V = [q]
    off = [pr[0][1] / 1000]
    U = [(0.5, 0.5)]
    F = []
    for r_, z in pr[1:]:
        for a in A:
            V.append(q + R * r_ * (np.cos(a) * x + np.sin(a) * y))
            off.append(z / 1000)
            U.append((0.5 + 0.1 * r_ * np.cos(a), 0.5 + 0.1 * r_ * np.sin(a)))
    F = [[0, 1 + j, 1 + (j + 1) % 24, 0] for j in range(24)] + [
        [1 + k * 24 + j, 1 + (k + 1) * 24 + j, 1 + (k + 1) * 24 + (j + 1) % 24, 1 + k * 24 + (j + 1) % 24]
        for k in range(6)
        for j in range(24)
    ]
    # rigid disc: use the centre triangle for every vertex
    V = np.array(V)
    T3 = np.repeat(t, len(V))
    bc = np.repeat(b, len(V), 0)
    S.put(name, (T3, bc), np.array(off), np.array(F), np.array(U), V - q)
    V = []
    F = []
    off = []  # thread cross
    for a in (np.pi / 4, -np.pi / 4):
        for s_ in (-1, 1):
            pass
        dx, dy = np.cos(a), np.sin(a)
        c = len(V)
        for u_, z in ((-0.30, 2.5), (-0.22, 2.95), (0.22, 2.95), (0.30, 2.5)):
            for w_ in (-0.075, 0.075):
                V.append(R * (u_ * (dx * x + dy * y) + w_ * (-dy * x + dx * y)))
                off.append(z / 1000)
        F += [[c, c + 2, c + 3, c + 1], [c + 2, c + 4, c + 5, c + 3], [c + 4, c + 6, c + 7, c + 5]]
    V = np.array(V)
    S.put(
        "thread",
        (np.repeat(t, len(V)), np.repeat(b, len(V), 0)),
        np.array(off),
        np.array(F),
        np.zeros((len(V), 2)),
        V,
    )


# turned twice and stitched: about 3 mm through, rounded at the fold, drawn in along the stitch line
HEM = [
    (18, -0.9),
    (15.5, -1.5),
    (12.6, -1.0),
    (10, -1.5),
    (3, -1.6),
    (0.6, -1.3),
    (-0.5, -0.5),
    (-0.6, 0.4),
    (0.4, 1.25),
    (2.5, 1.5),
    (9.6, 1.4),
    (11.6, 1.25),
    (12.6, 0.95),
    (13.6, 1.2),
    (15.4, 1.25),
    (17.2, 0.8),
    (18.6, -0.7),
]


def finish_shirt():
    S = Sheet("shirt")
    S.st["seat"] = LIFT
    S.N["seat"] = vnormals(LIFT, S.T)
    r, T = S.r, S.T
    lp = [l for l in loops(T) if len(l) > 40]
    arm = lambda p: np.abs(p[:, 0]) - (0.190 + np.maximum(0, 1.30 - p[:, 1]) * 0.9)
    for l in lp:
        c = r[l].mean(0)
        print("loop", len(l), c.round(3))
        if c[1] < 0.95:
            edging(S, l, HEM, 0.006, "shirt", noise=0.35)
            stitches(S, *S.edge, 12.6, 0.95)
        elif abs(c[0]) > 0.2:
            cuff = [
                (26, -1.2),
                (4, -1.5),
                (0.5, -1.2),
                (-1.8, 0.6),
                (-1.2, 3.2),
                (2, 4.6),
                (9, 5.0),
                (18, 5.1),
                (27, 5.2),
                (36, 5.1),
                (45, 5.0),
                (49, 4.7),
                (50.5, 3.9),
                (50, 2.9),
                (53, 2.7),
                (58, 2.7),
                (60, 2.2),
                (60.5, 0.9),
                (61, -0.2),
            ]
            edging(S, l, cuff, 0.0048, "shirt", wob=6.0, noise=2.1, seed=int(c[0] > 0) + 2)
        else:
            neckl = l
    # neck loop: open V edges get a facing, the rest carries the collar
    p = r[neckl]
    edging(
        S,
        neckl,
        [
            (22, -1.0),
            (16, -1.2),
            (2, -1.3),
            (0, -1.0),
            (-0.5, 0.0),
            (0, 1.0),
            (2, 1.3),
            (13, 1.3),
            (14, 1.0),
            (15, -0.2),
        ],
        0.006,
        "shirt",
        sm=8,
    )
    ph = np.radians(np.linspace(27, 333, 400))
    c = np.stack([0.078 * np.sin(ph), np.zeros(400), -0.004 - 0.092 * np.cos(ph)], 1)
    c[:, 1] = 1.490 + 0.42 * c[:, 2] + 0.004
    t_, q_, _ = S.g.closest(c, 0.08)
    c = q_
    c, _ = resample(c, 0.007)
    c = smoothloop(c, 14, False)
    n = len(c)
    s = np.linspace(0, 1, n)
    cen = np.array([0, 0, 0.0])
    out = c - cen
    out[:, 1] = 0
    out /= np.linalg.norm(out, axis=1, keepdims=True)
    end = np.minimum(s, 1 - s)
    up = np.array([0, 1.0, 0])
    st = 27 - 7 * np.exp(-((end / 0.05) ** 2))
    leaf = 46 + 20 * np.exp(-((end / 0.10) ** 2))
    rows = []
    tq, qq, bq = S.g.closest(c, 0.05)
    for h, o_, kind in (
        (0, -1, "s"),
        (0.5, -0.5, "s"),
        (0.93, 0, "s"),
        (1.03, 1.6, "s"),
        (1.0, 4.2, "s"),
        (0.86, 6.2, "l"),
        (0.60, 8.5, "l"),
        (0.30, 12, "l"),
        (0.0, 17, "l"),
        (-0.35, 23, "l"),
        (-0.36, 22, "l"),
        (-0.0, 15.5, "l"),
        (0.5, 8, "l"),
    ):
        lift = h * st if h >= 0 else h * leaf
        tp = np.where(end < 0.10, (1 - end / 0.10), 0) * (1 - h if kind == "l" else 0)
        tang = np.gradient(c, axis=0)
        tang /= np.linalg.norm(tang, axis=1, keepdims=True)
        rows.append(
            c
            + up * (lift[:, None] + 0) / 1000
            + out * o_ / 1000 * (1 + 0.12 * native.perlin(c + h * 0.05, 22.0, 8))[:, None]
        )
    C = np.stack(rows, 1).reshape(-1, 3)
    m = len(rows)
    g = Grid(S.st["bind"], T, 0.015)
    t_, q_, b_ = g.closest(C, 0.06)
    nb = (S.N["bind"][T[t_]] * b_[..., None]).sum(1)
    dist = ((C - q_) * nb).sum(1)
    lay = np.tile(np.array([0, 0, 0, 0, 0, 1, 1, 1, 1, 1, 0, 0, 0]), n)
    need = np.where(lay > 0, 0.0042, 0.0022)
    C = (
        C
        + nb
        * np.where(
            (lay + np.tile(np.r_[np.zeros(5), np.ones(8)], n) > 0) & (t_ >= 0), np.maximum(need - dist, 0), 0
        )[:, None]
    )
    ti = np.repeat(tq, m)
    bi = np.repeat(bq, m, 0)
    base = (S.st["bind"][T[ti]] * bi[..., None]).sum(1)
    L_ = np.r_[0, np.cumsum(np.linalg.norm(np.diff(c, axis=0), axis=1))]
    U = np.stack([np.repeat(L_, m) / 0.27, np.tile(np.arange(m) * 0.012 / 0.27, n)], 1)
    S.put("shirt", (ti, bi), np.zeros(len(C)), gridF(n, m), U, C - base)
    # placket
    ys = np.arange(0.836, 1.338, 0.0065)
    xs = np.array([-16.5, -16.0, -14.5, -12.6, -12.0, -11.4, -4, 4, 11.4, 12, 12.6, 14.5, 16.0, 16.5]) / 1000
    of = np.array([-0.3, 0.9, 1.5, 1.5, 1.1, 1.5, 1.6, 1.6, 1.5, 1.1, 1.5, 1.5, 0.9, -0.3]) / 1000
    G = np.stack(np.meshgrid(ys, xs, indexing="ij"), -1).reshape(-1, 2)
    loc = S.ray(np.stack([G[:, 1], G[:, 0], np.full(len(G), -0.6)], 1), np.array([0, 0, 1.0]))
    _e = np.ones(len(ys))
    _e[[0, -1]] = 0
    S.put(
        "shirt",
        loc,
        -0.0002
        + np.repeat(_e, len(xs))
        * np.tile(of, len(ys))
        * np.repeat(1 + 0.25 * native.perlin(np.stack([0 * ys, ys, 0 * ys], 1), 60.0, 4), len(xs)),
        gridF(len(ys), len(xs)),
        G[:, ::-1] / 0.27,
    )
    from scipy.ndimage import (
        gaussian_filter1d as gf1,
    )  # a stitched, doubled band stays straight where the single layer buckles

    offp = S.parts[-1]["off"]
    for k_, X_ in S.parts[-1]["P"].items():
        Y_ = X_.reshape(len(ys), len(xs), 3).copy()
        xa = Y_[..., 0].copy()
        sm = gf1(xa, 5.0, axis=0, mode="nearest")
        print("placket", k_, "lateral wobble mm", abs(xa - sm).max() * 1000)
        Y_[..., 0] = sm
        Y_ = Y_.reshape(-1, 3)
        for _ in range(2):
            t_, q_, b_ = Grid(S.st[k_], T, 0.015).closest(Y_, 0.05)
            n_ = (S.N[k_][T[t_]] * b_[..., None]).sum(1)
            n_ /= np.linalg.norm(n_, axis=1, keepdims=True)
            Y_ = Y_ + n_ * (offp - ((Y_ - q_) * n_).sum(1))[:, None]
        S.parts[-1]["P"][k_] = Y_
    for y in np.arange(1.316, 0.86, -0.088):
        button(S, [0, y, -0.6], [0, 0, 1.0])
    # seams
    x = r
    m_ = x[:, 1] > 1.2
    ga = arm(x)
    for sg in (-1, 1):
        for q in contour(S, ga, m_ & (x[:, 0] * sg > 0)):
            seam(S, q, "shirt")
        for q in contour(S, x[:, 2] - 0.004, (x[:, 0] * sg > 0.05) & (ga < 0) & (x[:, 1] < 1.33)):
            seam(S, q, "shirt")
    for q in contour(S, x[:, 1] - 1.375, (x[:, 2] > 0) & (ga < 0.0)):
        seam(S, q, "shirt", 3.5)
    cT = r[T].mean(1)
    isarm = arm(cT) > 0
    lab = np.where(cT[:, 2] > 0.004, 1, 0)
    bk = {}
    for s, k in (("l", 2), ("r", 4)):
        a, e, w = hd[f"upperarm_{s}"], hd[f"lowerarm_{s}"], hd[f"hand_{s}"]
        m = isarm & ((cT[:, 0] < 0) == (s == "l"))
        f = cT[m]
        u = np.where(
            (((f - e) @ (w - e)) > 0)[:, None],
            (w - e) / np.linalg.norm(w - e),
            (e - a) / np.linalg.norm(e - a),
        )
        rel = f - e
        s_ = np.cross(u, [0, 1.0, 0])
        s_ /= np.linalg.norm(s_, axis=1, keepdims=True)
        lab[m] = k + ((rel * s_).sum(1) > 0)

    def sf(p, a, b):
        if a >= 2 and b >= 2 and a // 2 == b // 2:
            s = "l" if a < 4 else "r"
            A_, E_, W_ = hd[f"upperarm_{s}"], hd[f"lowerarm_{s}"], hd[f"hand_{s}"]
            u = (W_ - E_) if (p - E_) @ (W_ - E_) > 0 else (E_ - A_)
            u = u / np.linalg.norm(u)
            q = p - E_
            q = q - u * (q @ u)
            return q[1] < 0
        return True

    ax = lambda c, l: (
        np.array([0, 1.0, 0])
        if l < 2
        else (hd["upperarm_l" if l < 4 else "upperarm_r"] - hd["hand_l" if l < 4 else "hand_r"])
        / np.linalg.norm(hd["upperarm_l"] - hd["hand_l"])
    )
    S.uv = chart_uv(S, lab, sf, ax)
    return S


def finish_trousers():
    S = Sheet("trousers")
    r, T = S.r, S.T
    S.st.update(TUCK)
    S.N = {k: vnormals(x, T) for k, x in S.st.items()}
    for l in loops(T):
        if len(l) < 40:
            continue
        c = r[l].mean(0)
        print("loop", len(l), c.round(3))
        if c[1] > 0.9:
            edging(
                S,
                l,
                [
                    (38, -0.8),
                    (30, -1.2),
                    (3, -1.6),
                    (0.3, -1.4),
                    (-0.7, 0),
                    (0.3, 1.4),
                    (3, 1.7),
                    (6, 1.7),
                    (6.6, 1.3),
                    (7.2, 1.7),
                    (20, 1.8),
                    (31, 1.7),
                    (31.6, 1.3),
                    (32.2, 1.7),
                    (36, 1.6),
                    (37.5, 1.2),
                    (38.2, -0.2),
                ],
                0.0075,
                "trousers",
                noise=0.3,
            )
        else:
            edging(
                S,
                l,
                [
                    (24, -1.1),
                    (3, -1.5),
                    (0.3, -1.3),
                    (-0.8, 0),
                    (0.3, 1.2),
                    (3, 1.4),
                    (18.6, 1.4),
                    (19.8, 0.95),
                    (21, 1.35),
                    (23, 1.3),
                    (24, -0.2),
                ],
                0.006,
                "trousers",
                noise=0.4,
            )
            stitches(S, *S.edge, 19.8, 0.95, "thread_dark", seed=2)
    x = r
    for sg in (-1, 1):
        lc = lambda y: np.interp(y, [0.07, 0.52, 0.96], [-0.013, -0.030, 0.004])
        xc = lambda y: sg * np.interp(y, [0.07, 0.52, 0.96], [0.195, 0.151, 0.112])
        g = x[:, 2] - lc(x[:, 1])
        for q in contour(S, g, (x[:, 0] * sg > 0) & ((x[:, 0] - xc(x[:, 1])) * sg > 0.01) & (x[:, 1] < 0.99)):
            seam(S, q, "trousers")
        for q in contour(
            S, g, (x[:, 0] * sg > 0.0) & ((x[:, 0] - xc(x[:, 1])) * sg < -0.01) & (x[:, 1] < 0.845)
        ):
            seam(S, q, "trousers")
        ya, yb = 0.985, 0.835
        t = np.linspace(0, 1, 40)
        sd = np.stack([np.full(40, 0.0), ya + (yb - ya) * t, np.zeros(40)], 1)
        az = np.radians(np.interp(t, [0, 1], [58, 14]))
        dr = np.stack([sg * np.cos(az), 0 * t, -np.sin(az)], 1)
        o = sd + dr * 0.6
        loc = S.ray(o, -dr)
        seam(S, S.restp(loc)[0], "trousers", 5.0, 1.1, 0.006)
    for q in contour(S, x[:, 0], (x[:, 1] > 0.80) & (x[:, 1] < 0.995)):
        seam(S, q, "trousers", 4.5, 0.9)
    q = [(0.0, 0.99), (0.030, 0.985), (0.034, 0.93), (0.028, 0.885), (0.004, 0.862)]
    q = np.array(
        [
            (
                np.interp(t, np.linspace(0, 1, 5), [a for a, _ in q]),
                np.interp(t, np.linspace(0, 1, 5), [b for _, b in q]),
            )
            for t in np.linspace(0.18, 1, 50)
        ]
    )
    loc = S.ray(np.stack([q[:, 0], q[:, 1], np.full(50, -0.6)], 1), np.array([0, 0, 1.0]))
    seam(S, S.restp(loc)[0], "trousers", 1.6, 0.5, 0.005)
    button(S, [0.004, 1.012, -0.6], [0, 0, 1.0], R=0.008)
    c = r[T].mean(1)
    lab = (c[:, 0] > 0) * 2 + (c[:, 2] > np.interp(c[:, 1], [0.07, 0.52, 0.96], [-0.013, -0.030, 0.004]))
    S.uv = chart_uv(S, lab, lambda *a: True, lambda c, l: np.array([0, 1.0, 0]))
    return S


def fold_states(A_, B_):
    import sys

    av = sys.argv
    sys.argv = ["x", "trousers"]
    import garment_sim as gs

    sys.argv = av
    import folds

    lap = lambda T, n: sp.diags(1 / np.asarray(adjacency(n, T)[1].sum(1)).ravel()) @ adjacency(n, T)[1]
    SA, SB = lap(A_.T, len(A_.r)), lap(B_.T, len(B_.r))
    bod = {k: gs.bodypose(p)[0] for k, p in (("bind", {}), ("seat", gs.SEAT), ("elb", gs.ELB))}
    BT = gs.BT_full
    for k in ("bind", "seat"):
        B_.st[k] = folds.trousers(folds.despike(B_.st[k], B_.r, B_.T, SB), B_.r, B_.T, k, bod[k], BT)
        B_.N[k] = vnormals(B_.st[k], B_.T)
    for k in ("bind", "seat", "elb"):
        x = folds.despike(A_.st[k], A_.r, A_.T, SA)
        if k == "seat":
            x = folds.lap_drop(x, A_.r, A_.T, B_.st["seat"], B_.T, SA)
        A_.st[k] = folds.shirt(x, A_.r, A_.T, k, bod[k], BT, hd)
        A_.N[k] = vnormals(A_.st[k], A_.T)


if __name__ == "__main__":
    # in every state the trousers are tucked 7 mm below the shirt wherever the shirt covers them
    A_ = Sheet("shirt")
    B_ = Sheet("trousers")
    fold_states(A_, B_)
    bd = np.zeros(len(A_.r), bool)
    [bd.__setitem__(l, True) for l in loops(A_.T)]
    E_, Ad = adjacency(len(B_.r), B_.T)
    Sm = sp.diags(1 / np.asarray(Ad.sum(1)).ravel()) @ Ad
    TUCK = {}
    _, Aa = adjacency(len(A_.r), A_.T)
    Sa = sp.diags(1 / np.asarray(Aa.sum(1)).ravel()) @ Aa
    bt = np.zeros(len(B_.r), bool)
    [bt.__setitem__(l, True) for l in loops(B_.T)]
    y = A_.st["seat"].copy()
    gb = Grid(B_.st["seat"], B_.T, 0.015)
    low = A_.r[:, 1] < 1.04
    for it in range(12):  # lift the seated shirt tail clear of the trousers
        t, q, b = gb.closest(y, 0.05)
        T_ = B_.T[t]
        n_ = (B_.N["seat"][T_] * b[..., None]).sum(1)
        n_ /= np.maximum(np.linalg.norm(n_, axis=1, keepdims=True), 1e-9)
        rim = (bt[T_] & (b > 1e-3)).any(1)
        o = np.where(
            (t >= 0) & ~rim & low,
            np.maximum(0.0045 + 0.0015 * ss(0.84, 0.89, A_.r[:, 1]) - ((y - q) * n_).sum(1), 0),
            0,
        )
        y = y + o[:, None] * n_
        if it < 9:
            m = np.minimum(1, Sa @ (Sa @ (o > 1e-5).astype(float)) * 3)[:, None] * 0.4 * low[:, None]
            y = y * (1 - m) + m * (Sa @ y)
    print("shirt lifted max mm", np.linalg.norm(y - A_.st["seat"], axis=1).max() * 1000)
    LIFT = y
    A_.st["seat"] = y
    A_.N["seat"] = vnormals(y, A_.T)
    for k in ("bind", "seat"):
        x = B_.st[k].copy()
        X_ = A_.st[k]
        g = Grid(X_, A_.T, 0.015)
        for it in range(4):
            t, q, b = g.closest(x, 0.045)
            T_ = A_.T[t]
            n_ = (A_.N[k][T_] * b[..., None]).sum(1)
            n_ /= np.maximum(np.linalg.norm(n_, axis=1, keepdims=True), 1e-9)
            rim = (bd[T_] & (b > 1e-3)).any(1)
            d_ = ((x - q) * n_).sum(1)
            o = np.where((t >= 0) & ~rim & (B_.r[:, 1] > 0.80), np.maximum(d_ + 0.007, 0), 0)[:, None] * -n_
            o = np.where(np.linalg.norm(o, axis=1, keepdims=True) > 0, o, (Sm @ o))
            x = x + o
            for _ in range(2):
                m = (np.linalg.norm(o, axis=1) > 0)[:, None] * 0.35
                x = x * (1 - m) + m * (Sm @ x)
        print(
            k,
            "tucked",
            (np.linalg.norm(x - B_.st[k], axis=1) > 1e-4).sum(),
            "max mm",
            np.linalg.norm(x - B_.st[k], axis=1).max() * 1000,
        )
        if (
            k == "seat"
        ):  # part-way through sitting the fly tents up between the thighs; sink it into the empty space there, under the shirt
            r_ = B_.r
            b_ = (
                (1 - ss(0.035, 0.095, np.abs(r_[:, 0])))
                * ss(0.745, 0.80, r_[:, 1])
                * (1 - ss(-0.05, -0.01, r_[:, 2]))
            )
            x = x - vnormals(x, B_.T) * (0.050 * b_)[:, None]
            for _ in range(8):
                x = x + 0.5 * b_[:, None] * (Sm @ x - x)
        TUCK[k] = x
    out = {}
    for n, f in (("shirt", finish_shirt), ("trousers", finish_trousers)):
        S = f()
        vs, uv, Tn = weld(S.T, S.uv)
        parts = [
            dict(
                name=n,
                P={k: v[vs] for k, v in S.st.items()},
                N={k: v[vs] for k, v in S.N.items()},
                W=S.W[vs],
                T=Tn,
                uv=uv,
            )
        ]
        for p in S.parts:
            t = tri(p["F"])
            t = t[(t[:, 0] != t[:, 1]) & (t[:, 1] != t[:, 2]) & (t[:, 2] != t[:, 0])]
            P = p["P"]["bind"]
            tn = np.cross(P[t[:, 1]] - P[t[:, 0]], P[t[:, 2]] - P[t[:, 0]])
            k = p["off"][t].min(1) > 0.0004
            if not k.any():
                k = slice(None)
                p["n"] = np.where(P[:, 1:2] > 0, P * [1, 0, 1], 0)
            if (tn * p["n"][t[:, 0]])[k].sum() < 0:
                t = t[:, ::-1]
            parts.append(dict(name=p["name"], P=p["P"], W=p["W"], T=t, uv=p["uv"]))
        out[n] = dict(parts=parts, M=S.M)
        print(
            n,
            sum(len(p["T"]) for p in parts),
            "tris",
            {
                k: sum(len(p["T"]) for p in parts[1:] if p["name"] == k)
                for k in set(p["name"] for p in parts[1:])
            },
        )
    pickle.dump(out, open(W + "garments.pkl", "wb"))
