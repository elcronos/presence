"""Real nail plates fitted to the nail beds of the base mesh; also seats the surrounding skin (nail folds)."""

from hand_field import *
from subd import *
from native import Grid
import scipy.sparse as sp


def ncell(i):
    x0 = 0.785
    s = 0.196
    return x0, 1 - 0.004 - (i + 1) * s, 0.205, s - 0.004  # uv cell x0,y0,w,h


if __name__ == "__main__":
    h = pickle.load(open(W + "hand_mesh.pkl", "rb"))
    V = h["V"].copy()
    if "Vpre" in h:
        V = h["Vpre"].copy()
    h["Vpre"] = V.copy()
    F, B, w = h["F"], h["B"], h["w"]
    J = setup()
    T = tri(F)
    q = (V - w) @ B * 1000
    n = vnormals(V, T) @ B
    nailF = h["nail"] > 0.5
    out = []
    gr_ = Grid(q, T, 3.0)
    for k, f in enumerate(FN):
        m = nailF & (h["share"][F].mean(1)[:, k] > 0.3)
        vi = np.unique(F[m])
        p = q[vi]
        o, x, y, z = J[f]["jf"][2]
        y = J[f]["fr"][2][:, 1]
        nz = n[vi].mean(0)
        nz = nz / np.linalg.norm(nz)
        yy = y - nz * (y @ nz)
        yy /= np.linalg.norm(yy)
        xx = np.cross(yy, nz)
        c = p.mean(0)
        Fr = np.stack([xx, yy, nz], 1)
        l = (p - c) @ Fr
        a, b = np.percentile(l[:, 0], [1, 99])
        y0, y1 = np.percentile(l[:, 1], [1, 99])
        print(f, "nail region w,l", b - a, y1 - y0, "verts", len(vi))
        # real nail plate sizes (mm): width x length incl. free edge
        Wd, Ln = {
            "thumb": (12.0, 13.2),
            "index": (10.2, 11.4),
            "middle": (10.6, 12.0),
            "ring": (9.9, 11.4),
            "pinky": (8.0, 9.0),
        }[f]
        c = c + Fr @ np.array([(a + b) / 2, 0, 0])
        l = (q - c) @ Fr
        ye = y1 - 0.7
        yb = ye - Ln
        fit = np.where(
            (np.abs(l[:, 0]) < Wd * 0.5)
            & (l[:, 1] > yb - 1)
            & (l[:, 1] < ye - 1.5)
            & ((n @ nz) > 0.3)
            & (np.abs(l[:, 2]) < 6)
        )[0]
        X, Y, Z = l[fit].T
        # transverse arch is imposed (radius ~0.62 width), longitudinal profile fitted
        k2 = 1 / (2 * 0.68 * Wd)
        M = np.stack([np.ones_like(X), Y, Y * Y], 1)
        core = np.abs(X) < Wd * 0.33
        co = np.linalg.lstsq(M[core], (Z + k2 * X * X)[core], rcond=None)[0]
        co[2] = np.clip(co[2], -0.02, -0.004)
        M1 = np.stack([np.ones_like(X), Y], 1)
        co[:2] = np.linalg.lstsq(M1[core], (Z + k2 * X * X - co[2] * Y * Y)[core], rcond=None)[0]
        surf = lambda X, Y: co[0] + co[1] * Y + co[2] * Y * Y - k2 * X * X - k2 * 0.018 * X**4 / (Wd / 11)
        hw = (
            lambda t: Wd
            / 2
            * np.minimum(1, (1 - np.clip(1 - t / 0.30, 0, 1) ** 2.4) ** 0.5 + 1e-3)
            * (1 - 0.16 * np.clip((t - 0.72) / 0.28, 0, 1) ** 2)
        )
        nx, ny = 17, 22
        tt = np.linspace(0, 1, ny) ** 1.45
        ss_ = np.linspace(-1, 1, nx)
        G = np.zeros((ny, nx, 3))
        UVn = np.zeros((ny, nx, 2))
        x0, yy0, cw, ch = ncell(k)
        for i, t in enumerate(tt):
            xs = ss_ * max(hw(t), 0.45)
            endc = 1.0 * (1 - (xs / (Wd / 2)) ** 2) * np.clip((t - 0.6) / 0.4, 0, 1)
            basec = 1.1 * (1 - (ss_) ** 2) * np.clip((0.2 - t) / 0.2, 0, 1)
            ys = yb + t * (Ln - 1.0) + endc - basec * 0
            zz = (
                surf(xs, ys)
                + 0.32
                - 0.55 * np.clip((0.10 - t) / 0.10, 0, 1)
                - 0.35 * np.clip((np.abs(xs) / (Wd / 2) - 0.86) / 0.14, 0, 1) ** 2
                + 0.10 * np.clip((t - 0.85) / 0.15, 0, 1)
            )
            o_ = np.stack([xs, ys, np.full(nx, 9.0)], 1)
            hit = gr_.ray(o_ @ Fr.T + c, -nz, 30.0)[0]
            zs = 9.0 - hit
            zz = np.where(np.isnan(hit), zz, np.minimum(zz, zs + 0.40 - 0.25 * (np.abs(ss_) > 0.95)))
            G[i] = np.stack([xs, ys, zz], 1)
            UVn[i] = np.stack(
                [
                    x0 + cw * (0.06 + 0.88 * (xs / Wd + 0.5)),
                    yy0 + ch * (0.06 + 0.88 * np.clip((ys - yb) / Ln, 0, 1)),
                ],
                1,
            )
        from scipy.ndimage import gaussian_filter as gf_

        G[..., 2] = (
            gf_(G[..., 2], (1.2, 1.0), mode="nearest") - 0.35 * np.clip((0.06 - tt) / 0.06, 0, 1)[:, None]
        )
        # skirt (thickness)
        P = G.reshape(-1, 3).tolist()
        U = UVn.reshape(-1, 2).tolist()
        Fq = [
            [i * nx + j, i * nx + j + 1, (i + 1) * nx + j + 1, (i + 1) * nx + j]
            for i in range(ny - 1)
            for j in range(nx - 1)
        ]
        rim = (
            [(i, 0) for i in range(ny - 1)]
            + [(ny - 1, j) for j in range(nx - 1)]
            + [(i, nx - 1) for i in range(ny - 1, 0, -1)]
            + [(0, j) for j in range(nx - 1, 0, -1)]
        )
        r = [i * nx + j for i, j in rim]
        b0 = len(P)
        for i, j in rim:
            P.append(
                (
                    G[i, j]
                    + [
                        -0.10 * np.sign(j - (nx - 1) / 2) * (j in (0, nx - 1)),
                        -0.10 * (i == ny - 1),
                        -(0.34 if i == ny - 1 else 0.5),
                    ]
                ).tolist()
            )
            U.append(UVn[i, j].tolist())
        for a_ in range(len(r)):
            b_ = (a_ + 1) % len(r)
            Fq.append([r[b_], r[a_], b0 + a_, b0 + b_])
        P = np.array(P)
        Fq = np.array(Fq)
        fn = np.cross(P[Fq[0, 1]] - P[Fq[0, 0]], P[Fq[0, 2]] - P[Fq[0, 0]])
        if fn[2] < 0:
            Fq = Fq[:, ::-1]
        out.append(dict(P=(P @ Fr.T + c) / 1000 @ B.T + w, F=Fq, uv=np.array(U)))
        # seat the skin: below the plate inside, raised fold outside the sides and base
        near = np.where((np.linalg.norm(l, axis=1) < Ln * 1.4) & ((n @ nz) > -0.15))[0]
        L = l[near]
        t = (L[:, 1] - yb) / (Ln - 1)
        he = hw(np.clip(t, 0, 1))
        inx = np.abs(L[:, 0]) - he
        iny = np.maximum(-t * (Ln - 1), (t - 1) * (Ln - 1))
        dist = np.where(
            (inx < 0) & (iny < 0), np.maximum(inx, iny), np.hypot(np.maximum(inx, 0), np.maximum(iny, 0))
        )
        dis = t > 0.93
        pl = surf(np.clip(L[:, 0], -Wd / 2, Wd / 2), L[:, 1])
        tgt = np.where(dist < 0, pl - 0.28, L[:, 2])
        wgt = np.where(dist < 0, 1.0, 0.0)
        ring = np.exp(-(((dist - 0.75) / 0.85) ** 2)) * (~dis) * (dist > -0.3)
        dz = (tgt - L[:, 2]) * wgt
        dz = np.clip(dz, -1.3, 1.3)
        foldz = np.where(dist >= 0, np.clip(pl + 0.32 - L[:, 2], -0.6, 1.1) * ring, 0)
        D = np.zeros(len(q))
        D[near] = dz + foldz
        V = V + np.outer(D, Fr[:, 2]) / 1000 @ B.T
    # light smoothing of touched skin only
    touched = np.linalg.norm(V - h["Vpre"], axis=1) > 1e-6
    E = np.unique(
        np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 3]], F[:, [3, 0]]]), 1), axis=0
    )
    nv = len(V)
    Ad = sp.csr_matrix((np.ones(2 * len(E)), (np.r_[E[:, 0], E[:, 1]], np.r_[E[:, 1], E[:, 0]])), (nv, nv))
    Sm = sp.diags(1 / np.asarray(Ad.sum(1)).ravel()) @ Ad
    for _ in range(2):
        V[touched] = 0.6 * V[touched] + 0.4 * (Sm @ V)[touched]
    h["V"] = V
    h["nails"] = out
    pickle.dump(h, open(W + "hand_mesh.pkl", "wb"))
    print("nail tris", sum(len(x["F"]) * 2 for x in out))
