"""Anatomical height + colour field of the left hand/forearm, evaluated at arbitrary surface points.
Inputs in the wrist-local frame, millimetres: x thumb side, y toward the fingers, z dorsal. Heights in mm."""

from common import *
from native import perlin, worley

FN = ("thumb", "index", "middle", "ring", "pinky")
ss = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))


def setup():
    d = pickle.load(open(W + "stage0.pkl", "rb"))
    g = pickle.load(open(W + "hand_geo.pkl", "rb"))
    B, w = g["B"], g["w"]
    J = {}
    L = lambda p: (p - w) @ B * 1000
    for f in FN:
        pts = [L(d["hd"][f"{f}_0{i}_l"]) for i in (1, 2, 3)] + [L(d["tl"][f"{f}_03_l"])]
        fr = [B.T @ d["R"][f"{f}_0{i}_l"] for i in (1, 2, 3)]
        jf = []
        for j in range(3):
            y = fr[j][:, 1] + (fr[j - 1][:, 1] if j else 0)
            x = fr[j][:, 0] + (fr[j - 1][:, 0] if j else 0)
            y = y / np.linalg.norm(y)
            x = x - y * (x @ y)
            x /= np.linalg.norm(x)
            jf.append((pts[j], x, y, np.cross(x, y)))
        J[f] = dict(p=pts, fr=fr, jf=jf)
    J["elbow"] = L(d["hd"]["lowerarm_l"])
    J["wc"] = L(np.array(d["watch"]["caseback"]))
    return J


def segdist(q, pl):
    """2D distance to polyline, arclength fraction"""
    pl = np.asarray(pl, "f4")
    best = np.full(len(q), 1e9, "f4")
    s = np.zeros(len(q), "f4")
    L = np.linalg.norm(np.diff(pl, axis=0), axis=1)
    c = np.r_[0, np.cumsum(L)]
    for i in range(len(pl) - 1):
        a, e = pl[i], pl[i + 1] - pl[i]
        t = np.clip(((q - a) @ e) / (e @ e), 0, 1)
        r = np.hypot(q[:, 0] - a[0] - t * e[0], q[:, 1] - a[1] - t * e[1])
        m = r < best
        best[m] = r[m]
        s[m] = (c[i] + t[m] * L[i]) / c[-1]
    return best, s


def spline(p, n=24):
    from scipy.interpolate import CubicSpline

    p = np.asarray(p, float)
    t = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
    return CubicSpline(t, p)(np.linspace(0, t[-1], n))


def field(q, n, share, J, fine=True):
    """q (N,3) mm local, n local normals, share (N,5) finger membership. returns dict of arrays"""
    q = q.astype("f4")
    n = n.astype("f4")
    N = len(q)
    z0 = np.zeros(N, "f4")
    dors = ss(-0.15, 0.35, n[:, 2])
    palm = 1 - ss(-0.35, 0.1, n[:, 2])
    hand = ss(-6, 6, q[:, 1])
    nz1 = perlin(q, 0.12, 3)
    nz2 = perlin(q, 0.45, 4)
    nz3 = perlin(q, 1.3, 5)
    wob = perlin(q, 0.06, 9)
    wob2 = perlin(q, 0.06, 10)
    low = z0.copy()
    hi = z0.copy()
    red = z0.copy()
    crease = z0.copy()
    vein = z0.copy()
    ph_f = z0.copy()
    w_f = z0.copy()
    callus = z0.copy()
    body = 1 - np.clip(share.sum(1), 0, 1)
    # ---- fingers
    for k, f in enumerate(FN):
        sh = share[:, k]
        m = np.where(sh > 0.02)[0]
        near = np.where(np.linalg.norm(q - J[f]["p"][0], axis=1) < 34)[0] if f != "thumb" else m
        idx = np.union1d(m, near)
        if not len(idx):
            continue
        Q = q[idx]
        s_ = sh[idx]
        n_ = n[idx]
        rr = 1.0 if f != "pinky" else 0.82
        for j in range(3):
            o, x, y, z = J[f]["jf"][j]
            r = Q - o
            u = r @ y
            a = r @ x
            dz = -(r @ z)
            fi = np.arctan2(a, dz)  # fi=0 dorsal
            R = 8.2 * rr
            arc = fi * R
            nd = -(n_ @ z)
            D_ = ss(-0.05, 0.45, nd)
            if j == 0 and f != "thumb":
                # knuckle head, valleys and loose skin folds
                g = np.exp(-((a / 5.8) ** 2) - ((u + 1) / 8.5) ** 2) * D_
                low[idx] += 1.7 * g * {"index": 1, "middle": 1.15, "ring": 0.95, "pinky": 0.9}[f]
                red[idx] += 0.75 * np.exp(-((a / 7) ** 2) - ((u + 1) / 8) ** 2) * D_
                e = np.exp(-((a / 7.5) ** 4) - ((u + 1) / 8) ** 2) * D_
                t = u / 1.75 + 0.35 * nz1[idx] * 2 + 0.25 * nz2[idx] + 0.02 * a * a / 4 * np.sign(u)
                c = np.abs(t - np.round(t))
                am = 0.5 + 0.5 * np.sin(np.round(t) * 2.4 + k)
                hi[idx] -= 0.13 * np.exp(-((c / 0.17) ** 2)) * e * am
                continue
            if j == 0:
                g = np.exp(-((a / 9) ** 2) - ((u - 2) / 11) ** 2) * D_
                low[idx] += 0.5 * g
                continue
            main = j == 1
            Dv = D_ * np.clip(s_ * 1.5, 0, 1)
            big = main or False
            # bony knuckle
            low[idx] += (0.75 if main else 0.35) * np.exp(-((arc / 7) ** 2) - (u / 7) ** 2) * Dv
            low[idx] -= (
                (0.35 if main else 0.2)
                * (np.exp(-(((u - 11) / 5) ** 2)) + np.exp(-(((u + 12) / 6) ** 2)))
                * np.exp(-((arc / 6) ** 2))
                * Dv
            )
            red[idx] += (
                (0.8 if main else 0.55) * np.exp(-((arc / 8) ** 4) - (u / (6.5 if main else 4.2)) ** 2) * Dv
            )
            A = 9.0 * rr
            ext = 5.6 if main else 3.0
            sp = 1.35 if main else 1.0
            uu = (
                u / (sp * (1 - 0.42 * np.clip(arc / A, -1, 1) ** 2) * rr)
                + 0.55 * nz1[idx]
                + 0.30 * nz2[idx]
                + 0.06 * k
            )
            c = np.abs(uu - np.round(uu))
            idl = np.round(uu)
            am = 0.55 + 0.45 * np.sin(idl * 2.17 + k * 1.3 + j)
            env = np.exp(-((np.abs(arc) / A) ** 3) - (np.abs(u) / ext) ** 3) * Dv
            brk = np.clip(
                1.1
                + 1.3
                * perlin(
                    np.stack([arc * 0.35, idl * 3.1, np.full_like(arc, k * 7 + j)], 1).astype("f4"), 1.0, 31
                ),
                0.15,
                1,
            )
            gv = np.exp(-((c / 0.26) ** 2)) * env * am * brk
            hi[idx] -= (0.17 if main else 0.10) * gv
            crease[idx] += 0.38 * gv
            hi[idx] += 0.07 * np.cos(2 * np.pi * uu) * env * am * 0.6
            # palmar flexion creases, placed on the creases already modelled in the base mesh
            ap = np.arctan2(a, -dz) * R
            Pv = (1 - ss(-0.25, 0.35, nd)) * np.clip(s_ * 1.5, 0, 1)
            envp = np.exp(-((np.abs(ap) / (10.5 * rr)) ** 4)) * Pv
            off = {1: (-0.4, 1.9, -2.6), 2: (-3.0, -1.2, -4.6)}[j]
            dep = {1: (0.55, 0.34, 0.12), 2: (0.5, 0.14, 0.12)}[j]
            for o_, de in zip(off, dep):
                br = np.clip(
                    0.75
                    + 0.9
                    * perlin(
                        np.stack([ap * 0.22, np.full_like(ap, o_ * 3.7 + k * 5 + j * 11), 0 * ap], 1).astype(
                            "f4"
                        ),
                        1.0,
                        41,
                    ),
                    0.12,
                    1,
                )
                l = (
                    u
                    - o_
                    * (
                        1
                        + 0.5
                        * perlin(
                            np.stack([ap * 0.09, np.full_like(ap, k * 3 + j + o_), 0 * ap], 1).astype("f4"),
                            1.0,
                            42,
                        )
                    )
                    - 0.010 * ap**2 * np.sign(o_ + 0.1)
                    - 0.8 * nz1[idx]
                    - 0.25 * nz2[idx]
                )
                hi[idx] -= 0.62 * de * br * np.exp(-((l / 0.55) ** 2)) * envp
                crease[idx] += 0.55 * de * br * np.exp(-((l / 0.75) ** 2)) * envp
                hi[idx] += 0.10 * np.exp(-(((np.abs(l) - 1.3) / 0.7) ** 2)) * envp
            low[idx] -= 0.25 * np.exp(-(((u - off[0]) / 2.0) ** 2)) * envp
            if j == 2:
                # fingertip pulp, colour, dermatoglyphs
                Lp = np.linalg.norm(J[f]["p"][3] - J[f]["p"][2])
                tip = ss(Lp * 0.25, Lp * 0.8, u) * np.clip(s_, 0, 1)
                red[idx] += 0.55 * tip * (0.35 + 0.65 * Pv)
                u0 = Lp * 0.52
                core = (
                    np.sqrt(ap**2 + np.where(u > u0, 1.0, 0.30) * (u - u0) ** 2)
                    + 0.8 * nz1[idx]
                    + 0.12 * nz2[idx]
                )
                flow = u * 0.9 - 0.03 * ap**2 + 0.8 * nz1[idx]
                bl = ss(1.0, 7.0, u)
                val = core * bl + (20 - flow) * (1 - bl)
                wt = (
                    ss(-3, 2, u) * np.clip(s_ * 1.5, 0, 1) * ss(0.15, -0.35, nd)
                    if False
                    else ss(-3, 2, u) * np.clip(s_ * 1.5, 0, 1) * (1 - ss(-0.35, 0.15, nd))
                )
                ph_f[idx] = np.where(wt > w_f[idx], val, ph_f[idx])
                w_f[idx] = np.maximum(w_f[idx], wt)
        # side seam of the finger and phalanx ridges
        o, x, y, z = J[f]["jf"][1]
        u = (Q - o) @ y
        a = (Q - o) @ x
        nd = -(n_ @ z)
        wt = np.clip(s_ * 1.5, 0, 1) * (1 - ss(-0.4, 0.1, nd)) * (1 - w_f[idx])
        ph = u + 0.025 * a * a + 0.8 * nz1[idx]
        up = wt > 0.0
        ph_f[idx] = np.where(up & (w_f[idx] < 0.5), ph, ph_f[idx])
        w_f[idx] = np.maximum(w_f[idx], wt * 0.85)
        if f != "thumb":
            # finger base crease (web line) on the palm side
            o, x, y, z = J[f]["jf"][0]
            u = (Q - o) @ y
            a = (Q - o) @ x
            Pv = 1 - ss(-0.25, 0.2, -(n_ @ z))
            base = {"index": 23, "middle": 24.5, "ring": 22.5, "pinky": 18}[f]
            for o_, de in ((base, 0.5), (base - 2.2, 0.2)):
                l = u - o_ - 0.02 * a * a - 0.6 * nz1[idx] - 0.2 * nz2[idx]
                e = np.exp(-((np.abs(a) / (9.5 * rr)) ** 6)) * Pv
                hi[idx] -= de * np.exp(-((l / 0.45) ** 2)) * e
                crease[idx] += 1.2 * de * np.exp(-((l / 0.6) ** 2)) * e
    # ---- extensor tendons, metacarpal valleys
    dh = dors * body * ss(2, 22, q[:, 1])
    P2 = q[:, :2]
    for f, am in (("index", 0.8), ("middle", 0.95), ("ring", 0.8), ("pinky", 0.55)):
        e = J[f]["p"][0][:2]
        di, s = segdist(P2, spline([[e[0] * 0.12, 4], [e[0] * 0.42, 40], [e[0] * 0.97, e[1] - 2]]))
        low += am * np.exp(-((di / 2.6) ** 2)) * dh * ss(0.12, 0.45, s) * (1 - 0.25 * nz1)
    mc = [J[f]["p"][0] for f in FN[1:]]
    for a, b in zip(mc[:-1], mc[1:]):
        c = (a + b) / 2
        di, s = segdist(P2, np.array([[c[0] * 0.55, 38], [c[0], c[1] + 2]]))
        low -= 0.95 * np.exp(-((di / 4.2) ** 2)) * dh * ss(0.05, 0.7, s)
        g = np.exp(-(((q[:, 0] - c[0] * 1.05) / 4.2) ** 2) - ((q[:, 1] - c[1] - 6) / 6) ** 2) * dors
        low -= 0.9 * g
    # first dorsal interosseous + EPL tendon to the thumb, snuff box
    di, s = segdist(P2, np.array([[27, 42], [31, 74]]))
    low += 0.9 * np.exp(-((di / 8) ** 2)) * dors * body
    t1 = J["thumb"]["jf"][1][0]
    di, s = segdist(P2, spline([[6, 0], [20, 22], [t1[0] - 1, t1[1]]]))
    low += 0.6 * np.exp(-((di / 2.6) ** 2)) * dors * (1 - share[:, 1:].sum(1)).clip(0, 1) * ss(0, 0.2, s)
    # ulnar styloid, radius, forearm tendons on the palm side of the wrist
    low += 2.1 * np.exp(-(((q[:, 0] + 19) / 7.5) ** 2) - ((q[:, 1] + 19) / 8.5) ** 2) * dors
    for x0, am in ((3, 0.8), (8.5, 0.6)):
        low += (
            am
            * np.exp(-(((q[:, 0] - x0 - 0.02 * q[:, 1]) / 2.5) ** 2))
            * palm
            * ss(-75, -20, q[:, 1])
            * (1 - ss(-6, 14, q[:, 1]))
        )
    # ---- veins
    warp = np.stack([wob * 3.2, wob2 * 3.2], 1)
    V2 = P2 + warp.astype("f4")
    veins = [
        (
            [
                [-27, 78],
                [-26, 60],
                [-22, 42],
                [-17, 22],
                [-20, 2],
                [-22, -22],
                [-17, -55],
                [-6, -105],
                [4, -160],
                [10, -210],
            ],
            1.0,
        ),
        ([[-9, 80], [-12, 64], [-17, 50], [-22, 42]], 0.85),
        (
            [
                [-10, 82],
                [-7, 62],
                [0, 46],
                [7, 30],
                [17, 14],
                [22, -6],
                [23, -35],
                [17, -80],
                [13, -140],
                [20, -210],
            ],
            1.0,
        ),
        ([[12, 84], [11, 70], [5, 55], [0, 46]], 0.8),
        ([[29, 66], [24, 48], [17, 30], [17, 14]], 0.6),
        ([[-22, 42], [-12, 38], [-4, 40], [0, 46]], 0.6),
        ([[-22, -22], [-8, -48], [6, -70], [17, -80]], 0.7),
        ([[-17, -55], [-26, -90], [-30, -140], [-24, -200]], 0.6),
        ([[36, 132], [30, 112], [21, 98], [12, 84]], 0.4),
        ([[-6, 136], [-3, 116], [-7, 100], [-10, 82]], 0.4),
        ([[-34, 124], [-26, 108], [-18, 94], [-9, 80]], 0.4),
    ]
    dv = ss(0.0, 0.45, n[:, 2]) * np.clip(1 - 0.7 * share.sum(1), 0, 1)
    for pl, am in veins:
        di, s = segdist(V2, spline(pl, 40))
        fade = ss(0, 0.1, s) * (1 - ss(0.9, 1.0, s))
        vv = am * fade * np.clip(0.75 + 0.5 * nz1, 0.2, 1.2)
        wd = 1.55 + 0.45 * am
        low += 0.72 * np.exp(-((di / wd) ** 2)) * vv * dv * (0.55 + 0.45 * hand)
        vein = np.maximum(vein, np.exp(-((di / (wd * 1.35)) ** 2)) * vv * dv)
    pv = (1 - ss(-0.6, -0.1, n[:, 2])) * (1 - ss(-8, 12, q[:, 1]))
    for pl, am in (
        ([[4, 0], [-2, -40], [2, -90], [10, -150], [8, -220]], 0.8),
        ([[14, -5], [16, -50], [8, -90]], 0.6),
        ([[-14, -2], [-16, -60], [-8, -130], [4, -180]], 0.6),
    ):
        di, s = segdist(V2, spline(pl, 30))
        vv = am * ss(0, 0.08, s) * (1 - ss(0.9, 1, s))
        low += 0.25 * np.exp(-((di / 1.5) ** 2)) * vv * pv
        vein = np.maximum(vein, np.exp(-((di / 1.9) ** 2)) * vv * pv * 0.95)
    # ---- palm lines
    pb = palm * np.clip(1.15 - share.sum(1), 0, 1) * ss(-2, 10, q[:, 1])
    PW = P2 + np.stack([wob * 4.0 + nz1 * 0.8 + nz2 * 0.3, wob2 * 4.0 + nz1 * 0.7 - nz2 * 0.3], 1).astype(
        "f4"
    )
    pl_ = [
        ([[37, 84], [28, 76], [17, 60], [10, 40], [9, 20], [12, 8]], 0.75),
        ([[37, 85], [22, 80], [2, 68], [-16, 52], [-28, 40]], 0.6),
        ([[-40, 66], [-26, 72], [-8, 82], [4, 96], [9, 104]], 0.65),
        ([[2, 14], [0, 40], [-3, 66], [-4, 84]], 0.25),
        ([[-20, 22], [-16, 44], [-14, 62]], 0.18),
        ([[24, 66], [30, 58]], 0.2),
        ([[14, 52], [26, 42]], 0.2),
        ([[12, 40], [25, 32]], 0.16),
        ([[-32, 52], [-22, 58]], 0.18),
        ([[-34, 56], [-27, 60]], 0.15),
        ([[-6, 60], [6, 72]], 0.18),
        ([[-14, 30], [2, 44]], 0.14),
        ([[14, 84], [20, 74]], 0.16),
        ([[-20, 82], [-12, 70]], 0.15),
    ]
    for pl, de in pl_:
        di, s = segdist(PW, spline(pl, 30) if len(pl) > 2 else np.array(pl))
        e = pb * ss(0, 0.12, s) * (1 - 0.8 * ss(0.75, 1.0, s))
        wd = 0.55 + 0.75 * de
        brk = np.clip(0.72 + 0.8 * nz1 + 0.25 * nz2, 0.1, 1)
        hi -= 0.62 * de * brk * np.exp(-((di / wd) ** 2)) * e
        low -= de * 0.7 * np.exp(-((di / 3.2) ** 2)) * e
        crease += 0.8 * de * brk * np.exp(-((di / (wd * 1.2)) ** 2)) * e
    low += (
        1.6 * np.exp(-(((q[:, 0] - 24) / 12) ** 2) - ((q[:, 1] - 34) / 17) ** 2)
        + 1.0 * np.exp(-(((q[:, 0] + 24) / 9) ** 2) - ((q[:, 1] - 32) / 20) ** 2)
        - 1.0 * np.exp(-(((q[:, 0] + 3) / 10) ** 2) - ((q[:, 1] - 55) / 14) ** 2)
        + 0.6 * np.exp(-(((q[:, 1] - 88) / 7) ** 2)) * (np.abs(q[:, 0]) < 44)
    ) * pb
    low[:] = low
    # wrist creases (palm side) and dorsal wrist lines
    # each line wanders, thins out and stops on its own; the skin between them is slightly full
    for k_, (y0, de) in enumerate(((2, 0.30), (-3.2, 0.20), (-8.5, 0.08))):
        xx = np.stack([q[:, 0] * 0.075, np.full(N, k_ * 5.3), z0], 1).astype("f4")
        mv = perlin(xx, 1.0, 71, 2)
        br = np.clip(0.62 + 1.1 * perlin(xx, 1.0, 72, 2), 0.04, 1)
        l = q[:, 1] - y0 - 0.004 * q[:, 0] ** 2 - 1.6 * mv - 1.6 * wob - 0.5 * nz1 - 0.3 * nz2
        e = (1 - ss(-0.3, 0.25, n[:, 2])) * br
        hi -= de * np.exp(-((l / 0.62) ** 2)) * e
        hi += 0.25 * de * np.exp(-(((np.abs(l) - 1.7) / 0.9) ** 2)) * e
        crease += 0.8 * de * np.exp(-((l / 0.8) ** 2)) * e
    for y0, de in ((6, 0.12), (3, 0.15), (-1, 0.12), (-5, 0.08)):
        l = q[:, 1] - y0 - 2.0 * wob - 0.6 * nz1
        hi -= 0.55 * de * np.exp(-((l / 0.4) ** 2)) * dors * np.clip(0.35 + 1.3 * nz1, 0, 1)
    out = dict(
        low=low,
        red=np.clip(red, 0, 1.3),
        crease=np.clip(crease, 0, 1),
        vein=vein,
        dors=dors,
        palm=palm,
        body=body,
    )
    if fine:
        # dermatoglyph weight on palm
        wp = palm * np.clip(1.2 - share.sum(1), 0, 1) * ss(-4, 8, q[:, 1])
        php = 0.75 * q[:, 0] + 0.55 * q[:, 1] + 0.008 * (q[:, 0] - 10) ** 2 + 3 * wob + 0.4 * nz1
        ph = np.where(w_f > 0.3, ph_f, php)
        wr = np.maximum(w_f, wp * 0.75)
        rid = np.sin(2 * np.pi * ph / 0.52 + 0.8 * nz3)
        hi += 0.022 * rid * wr * (1 - np.clip(crease * 1.5, 0, 1))
        swe = worley(q, 1.4, 77)[0]
        hi -= 0.02 * np.exp(-((swe / 0.13) ** 2)) * wr
        # secondary palm micro lines
        a1, a2, _ = worley(q * np.array([1, 0.62, 1], "f4") + 0.7 * np.stack([nz1, nz2, nz1], 1), 0.30, 21)
        hi -= 0.055 * np.exp(-(((a2 - a1) / 0.045) ** 2)) * np.maximum(wp, 0.5 * w_f)
        # dorsal polygonal line network, two scales, stretched across the limb
        gl = 1 - np.clip(wr * 1.4, 0, 1)
        qa = q + 0.45 * np.stack([nz2, nz3 * 0.6, nz2], 1)
        a1, a2, c1 = worley(qa * np.array([0.80, 1.12, 0.95], "f4"), 0.92, 51)
        b1, b2, c2 = worley(qa, 1.75, 52)
        strg = 0.75 + 0.6 * nz1
        l1 = np.exp(-(((a2 - a1) / 0.10) ** 2))
        l2 = np.exp(-(((b2 - b1) / 0.13) ** 2))
        hi += gl * (-0.058 * l1 * strg - 0.032 * l2 + 0.016 * (c1 - 0.5) + 0.008 * (c2 - 0.5))
        # follicles / pores
        p1, _, pr = worley(q, 0.55, 61)
        pore = np.exp(-((p1 / 0.085) ** 2)) * (pr > 0.3) * gl
        hi -= 0.075 * pore
        p2, _, pr2 = worley(q, 1.25, 62)
        pore2 = np.exp(-((p2 / 0.15) ** 2)) * (pr2 > 0.35) * gl
        hi -= 0.028 * pore2
        hi += 0.012 * perlin(q, 3.1, 63) * gl + 0.03 * nz3 * gl * 0.5 + 0.05 * nz2 * 0.6
        out.update(ridge=wr, rid=rid, net=l1 * gl, pore=pore, nz=(nz1, nz2, nz3))
    out["hi"] = hi
    return out
