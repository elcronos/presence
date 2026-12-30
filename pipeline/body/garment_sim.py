from cloth import *
from skin import *
import sys, time

ss = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))
d = pickle.load(open(W + "stage0.pkl", "rb"))
P0 = d["P"]
hd = d["hd"]
rg = Rig(json.load(open(OUT + "bones.json")))
A0 = np.zeros((len(P0), len(rg.n)))
_w = np.load(W + "w0.npy")
A0[:, : _w.shape[1]] = _w
gr = pickle.load(open(W + "garment_rest.pkl", "rb"))
BT = gr["bodyT"]
used = np.unique(BT)
mp = -np.ones(len(P0), int)
mp[used] = np.arange(len(used))
BT = mp[BT]
BV = P0[used]
BW = A0[used]
hand = BW[
    :, [i for i, n in enumerate(rg.n) if n.startswith(("hand", "index", "middle", "ring", "pinky", "thumb"))]
].sum(1)
BT = BT[(BV[BT][:, :, 1].max(1) < 1.60) & (hand[BT].max(1) < 0.5)]
if sys.argv[1:2] == ["shirt"]:
    BT = BT[BV[BT][:, :, 1].min(1) > 0.975]  # below the waist the trousers are the collision surface
_th = BW[:, [rg.i["thigh_l"], rg.i["thigh_r"]]].sum(1)
_cr = (_th > 0.12) & (_th < 0.88) & (BV[:, 1] > 0.70) | (
    (BV[:, 1] < 0.565) & (BV[:, 1] > 0.455) & (BV[:, 2] > 0.02)
)
BT_full = BT
BT_sit = BT[~_cr[BT].any(1)]
BT_null = BT[_cr[BT].any(1)] if sys.argv[1:2] != ["shirt"] else BT[:0]


def bodypose(p):
    M, _ = rg.pose(p)
    q = np.einsum("vk,kij->vij", BW, M)
    return np.einsum("vij,vj->vi", q[:, :3, :3], BV) + q[:, :3, 3], M


def lerp(p, t):
    return {b: [(a, x * t) for a, x in l] for b, l in p.items()}


def wmap(V, T, smooth, ex=()):
    g = Grid(BV, BT, 0.02)
    t, q, b = g.closest(V, 0.3)
    w = np.einsum("vk,vkj->vj", b, BW[BT[t]])
    for n in ex:
        pass
    E, A = adjacency(len(V), T)
    S = sp.diags(1 / np.maximum(np.asarray(A.sum(1)).ravel(), 1)) @ A
    for _ in range(smooth):
        w = 0.5 * w + 0.5 * (S @ w)
    j = np.argsort(-w, 1)[:, :4]
    o = np.zeros_like(w)
    np.put_along_axis(o, j, np.take_along_axis(w, j, 1), 1)
    o[o < 0.004] = 0
    return o / o.sum(1, keepdims=True)


def apply(M, Wt, V):
    q = np.einsum("vk,kij->vij", Wt, M)
    return np.einsum("vij,vj->vi", q[:, :3, :3], V) + q[:, :3, 3]


def unapply(M, Wt, V):
    q = np.einsum("vk,kij->vij", Wt, M)
    return np.einsum("vij,vj->vi", np.linalg.inv(q[:, :3, :3]), V - q[:, :3, 3])


X = (1, 0, 0)
BEND = float(os.environ.get("BEND", "6e-3"))
SEAT = {
    "thigh_l": [(X, 84)],
    "thigh_r": [(X, 84)],
    "calf_l": [(X, 86)],
    "calf_r": [(X, 86)],
    "spine_01": [(X, -4)],
    "spine_02": [(X, 6)],
}
SEAT["thigh_l"] += [((0, 0, 1), 0)]
ELB = {"lowerarm_l": [(X, 62)], "lowerarm_r": [(X, 62)]}


def rel(p0, t):
    return p0


def simulate(cl, Wt, V0, pin, extraB, pose, nmove, nset, log, **kw):
    """animate from the current state (bind) into pose; pinned vertices follow skinning"""
    B0, _ = bodypose({})
    t0 = time.time()
    ch = 4
    BT = BT_sit if "thigh_l" in pose else BT_full

    def full(t):
        p = lerp(pose, t)
        b, M = bodypose(p)
        return b, M

    prev, Mp = full(0 if nmove else 1)
    ex0 = extraB(0) if extraB else None
    for k in range(nmove // ch + nset // ch):
        t = ss(0, 1, min((k + 1) * ch / max(nmove, 1), 1.0)) if nmove else 1.0
        b, M = full(t)
        if nmove and k * ch < nmove:
            cl.x = apply(M, Wt, unapply(Mp, Wt, cl.x))
            cl.v[:] *= 0.5
            prev = b
        Mp = M
        if pin.any():
            cl.x[pin] = apply(M, Wt[pin], V0[pin])
        if extraB:
            ex1, exT = extraB(t)
            ex0 = ex1
            T_ = np.concatenate([BT, exT + len(b)])
            B0_, B1_ = np.concatenate([prev, ex0 if not isinstance(ex0, tuple) else ex0[0]]), np.concatenate(
                [b, ex1]
            )
            ex0 = ex1
        else:
            T_, B0_, B1_ = BT, prev, b
        na = len(T_)
        T_ = np.concatenate([T_, BT_null]) if BT is BT_sit else T_
        cl.run(B0_, B1_, T_, ch, nact=na, **kw)
        prev = b
    print(
        log,
        "%.1fs" % (time.time() - t0),
        "max edge strain",
        np.percentile(
            np.linalg.norm(cl.x[cl.ci[cl.isE, 0]] - cl.x[cl.ci[cl.isE, 1]], axis=1) / cl.rest[cl.isE] - 1,
            [50, 99],
        ),
    )
    return M


neck = lambda V: np.hypot(V[:, 0] / 0.074, (V[:, 2] + 0.004) / 0.088)
NPL = lambda V: V[:, 1] - (1.490 + 0.42 * V[:, 2])


def heal(x, rest, T, thr=0.35, it=60):
    E, A = adjacency(len(x), T)
    l0 = np.linalg.norm(rest[E[:, 0]] - rest[E[:, 1]], axis=1)
    S = sp.diags(1 / np.maximum(np.asarray(A.sum(1)).ravel(), 1)) @ A
    x = x.copy()
    bd = np.zeros(len(x), bool)
    [bd.__setitem__(l, True) for l in loops(T)]
    for r_ in range(4):
        l = np.linalg.norm(x[E[:, 0]] - x[E[:, 1]], axis=1) / l0
        bad = np.zeros(len(x))
        bad[E[(l > 1 + thr) | (l < 0.35)].ravel()] = 1
        for _ in range(3):
            bad = np.maximum(bad, np.minimum(1, (A @ bad))) * 1.0
        bad[bd] = 0
        k = bad[:, None] * 0.6
        for _ in range(it):
            x = x * (1 - k) + k * (S @ x)
    return x


def shirt_cuts(V, T):
    x, y, z = V.T
    r = V.copy()
    el = 0.5
    g = np.where(V[:, 1] > 1.36, np.maximum(1 - neck(V), np.where(neck(V) < 1.16, NPL(V) / 0.08, -1)), -1.0)
    V, T, (r,) = cut(V, T, g * 0.08, attrs=(r,))
    V, T, (r,) = cut(V, T, (0.832 + 0.052 * ss(0.05, 0.17, np.abs(V[:, 0]))) - V[:, 1], attrs=(r,))
    for s in "lr":
        e = hd[f"lowerarm_{s}"]
        f = d["R"][f"lowerarm_{s}"][:, 1]
        sg = -1 if s == "l" else 1
        g = (V - e) @ f - 0.092
        g = np.where((V[:, 0] * sg > 0.28) & (V[:, 1] > 1.0), g, -1.0)
        V, T, (r,) = cut(V, T, g, attrs=(r,))
    # open neck, V down to the second button
    y = V[:, 1]
    w = np.interp(y, [1.335, 1.38, 1.47], [-0.004, 0.014, 0.034])
    g = np.where((V[:, 2] < 0) & (y > 1.30), w - np.abs(V[:, 0]), -1.0)
    V, T, (r,) = cut(V, T, g, attrs=(r,))
    return largest(V, T, (r,))


if __name__ == "__main__":
    res = {}
    which = sys.argv[1]
    if which == "trousers":
        V, F = gr["trousers"]
        T = tri(np.array([f if len(f) == 4 else f + [f[-1]] for f in F]))
        T = T[(T[:, 0] != T[:, 1]) & (T[:, 1] != T[:, 2]) & (T[:, 2] != T[:, 0])]
        r = V.copy()
        V, T, (r,) = cut(V, T, V[:, 1] - 1.032, attrs=(r,))
        V, T, (r,) = cut(V, T, 0.024 - V[:, 1], attrs=(r,))
        V, T, _ = largest(V, T)
        n0 = vnormals(V, T)
        if (n0 * (V - [0, 0.6, 0]))[:, [0, 2]].sum() < 0:
            T = T[:, ::-1]
        Wt = wmap(V, T, 25)
        cl = Cloth(V, T, bend=BEND)
        pin = V[:, 1] > 1.000
        cl.w[pin] = 0
        cl.tether(V, pin, 1.05)
        cl.crumple(V, 0.012, 0.028)
        rest = V.copy()
        # gentle rest-length noise breaks symmetry
        st_ = sys.argv[2]
        cp = W + "cp_trousers.npy"
        if st_ == "bind":
            simulate(cl, Wt, rest, pin, None, {}, 0, 160, "trousers bind", gap=0.003, iters=14)
            np.save(cp, cl.x)
            sys.exit()
        bind = np.load(cp)
        kw = dict(gap=0.003, iters=24, fric=float(os.environ.get("FR", ".05")))
        cl.rest[cl.cst[-2] :] *= 1.12
        _m = (rest[cl.ci[:, 0]] + rest[cl.ci[:, 1]]) / 2
        _d = np.abs((rest[cl.ci[:, 0]] - rest[cl.ci[:, 1]])[:, 1]) / np.maximum(
            np.linalg.norm(rest[cl.ci[:, 0]] - rest[cl.ci[:, 1]], axis=1), 1e-9
        )  # take up the front rise slack that would tent over the lap
        cl.rest *= np.where(
            cl.comp > 0,
            1
            - 0.20
            * _d
            * ss(0.76, 0.83, _m[:, 1])
            * (1 - ss(0.965, 1.0, _m[:, 1]))
            * (1 - ss(-0.03, 0.03, _m[:, 2])),
            1,
        )
        if st_ == "seat":
            cl.x = bind.copy()
            cl.v[:] = 0
            M = simulate(cl, Wt, rest, pin, None, SEAT, 240, 20, "trousers seated", **kw)
            np.savez(W + "cp_trS.npz", x=cl.x, v=cl.v, M=M)
            sys.exit()
        q = np.load(W + "cp_trS.npz")
        cl.x, cl.v = q["x"].copy(), q["v"].copy()
        simulate(cl, Wt, rest, pin, None, SEAT, 0, 140, "trousers seated2", **kw)
        seat = heal(cl.x, rest, T)
        E_, A_ = adjacency(len(rest), T)
        S_ = sp.diags(1 / np.asarray(A_.sum(1)).ravel()) @ A_
        k_ = (0.6 * ss(0.40, 0.48, rest[:, 1]) * (1 - ss(0.56, 0.64, rest[:, 1])))[:, None]
        for _ in range(22):
            seat = seat * (1 - k_) + k_ * (S_ @ seat)
        M = q["M"]
        pickle.dump(
            dict(rest=rest, T=T, bind=bind, seat=seat, Mseat=M, W=Wt), open(W + "sim_trousers.pkl", "wb")
        )
    else:
        V, F = gr["shirt"]
        T = tri(np.array([f if len(f) == 4 else f + [f[-1]] for f in F]))
        T = T[(T[:, 0] != T[:, 1]) & (T[:, 1] != T[:, 2]) & (T[:, 2] != T[:, 0])]
        V, T, (r,) = shirt_cuts(V, T)
        n0 = vnormals(V, T)
        if (n0 * (V - [0, 1.2, 0]))[:, [0, 2]].sum() < 0:
            T = T[:, ::-1]
        tr = pickle.load(open(W + "sim_trousers.pkl", "rb"))
        tT = tr["T"]
        ok = tr["rest"][tT][:, :, 1].min(1) > 0.62
        tT = tT[ok]
        nt = vnormals(tr["bind"], tr["T"])
        Wt = wmap(V, T, 30)
        cl = Cloth(V, T, bend=BEND)
        rest = V.copy()
        y = V[:, 1]
        pin = (neck(V) < 1.30) & (NPL(V) > -0.022) & (y > 1.36) & (V[:, 2] > -0.066)
        cl.w[pin] = 0
        cl.tether(V, pin, 1.02)
        cl.crumple(V, 0.010, 0.028, 11)
        _st = (np.abs(V[:, 0]) < 0.03 + 0.03 * ss(1.33, 1.45, y)) & (V[:, 2] < 0)
        _k = _st[cl.ci].all(1)
        cl.rest[_k] = np.linalg.norm(V[cl.ci[_k, 0]] - V[cl.ci[_k, 1]], axis=1)
        cl.comp[_k & (cl.comp > 0) & ~cl.isE] *= 0.02
        print("pinned", pin.sum(), len(V), len(T), "loops", [len(l) for l in loops(T)])
        # trousers interpolated between bind and seated as an extra collision layer
        Mt = tr["Mseat"]
        dB = unapply(Mt, tr["W"], tr["seat"]) - tr["bind"]
        dB *= np.clip(0.26 / np.maximum(np.linalg.norm(dB, axis=1), 1e-9), 0, 1)[:, None]

        def exb(pose):
            def f(t):
                M, _ = rg.pose(lerp(pose, t))
                return apply(M, tr["W"], tr["bind"] + (dB * t if "thigh_l" in pose else 0)), tT

            return f

        fr = (np.abs(V[:, 0]) < 0.02) & (V[:, 2] < 0) & (y < 1.34)
        cl.comp[np.isin(cl.ci, np.where(fr)[0]).all(1) & ~cl.isE] *= 0.08  # interfaced placket
        lp = loops(T)
        st_ = sys.argv[2]
        kw = dict(gap=0.0035, iters=14)
        if st_ == "bind":
            simulate(cl, Wt, rest, pin, exb({}), {}, 0, 120, "shirt bind", **kw)
            np.savez(W + "cp_shirt0.npz", x=cl.x, v=cl.v)
        if st_ == "bind2":
            q = np.load(W + "cp_shirt0.npz")
            cl.x, cl.v = q["x"].copy(), q["v"].copy()
            simulate(cl, Wt, rest, pin, exb({}), {}, 0, 120, "shirt bind2", **kw)
            np.save(W + "cp_shirt.npy", cl.x)
        if st_ == "seat":
            cl.x = np.load(W + "cp_shirt.npy")
            M = simulate(cl, Wt, rest, pin, exb(SEAT), SEAT, 120, 40, "shirt seated", **kw)
            np.savez(W + "cp_shirtS.npz", x=cl.x, v=cl.v, M=M)
        if st_ == "seat2":
            q = np.load(W + "cp_shirtS.npz")
            cl.x, cl.v = q["x"].copy(), q["v"].copy()
            simulate(cl, Wt, rest, pin, exb(SEAT), SEAT, 0, 120, "shirt seated2", **kw)
            np.savez(W + "cp_shirtS2.npz", x=heal(cl.x, rest, T), M=q["M"])
        if st_ == "elb":
            cl.x = np.load(W + "cp_shirt.npy")
            M = simulate(cl, Wt, rest, pin, exb(ELB), ELB, 80, 80, "shirt elbow", **kw)
            np.savez(W + "cp_shirtE.npz", x=cl.x, M=M)
        o = dict(rest=rest, T=T, W=Wt)
        for k, f in (("bind", "cp_shirt.npy"), ("seat", "cp_shirtS2.npz"), ("elb", "cp_shirtE.npz")):
            if os.path.exists(W + f):
                q = np.load(W + f)
                o[k] = q if f.endswith("npy") else q["x"]
            if os.path.exists(W + f) and f.endswith("npz"):
                o["M" + k] = q["M"]
        pickle.dump(o, open(W + "sim_shirt.pkl", "wb"))
