"""Unbranded 39 mm dress/field watch, modelled in mm in the watch frame (X = 3 h / toward hand, Y = 12 h, Z out of dial, z=0 case back)."""

from hand_field import *
from subd import *
from native import Grid
from scipy.interpolate import splprep, splev


class M:
    def __init__(s):
        s.P = []
        s.F = []
        s.U = []
        s.n = 0

    def add(s, P, F, U=None):
        P = np.asarray(P, float)
        s.P.append(P)
        s.F += [[int(a) + s.n for a in f] for f in F]
        s.U.append(np.zeros((len(P), 2)) if U is None else np.asarray(U, float))
        s.n += len(P)

    def get(s):
        P = np.concatenate(s.P)
        T = np.array([[f[0], f[i], f[i + 1]] for f in s.F for i in range(1, len(f) - 1)])
        return P, T, np.concatenate(s.U)


def lathe(m, prof, n=128, split=25, axis=None):
    """prof [(r,z)] outward/up order; hard edges by duplicating points where the angle exceeds split deg. winding: outside on the left->right of travel"""
    pr = []
    prof = [np.array(p, float) for p in prof]
    for i, p in enumerate(prof):
        pr.append(p)
        if 0 < i < len(prof) - 1:
            a, b = p - prof[i - 1], prof[i + 1] - p
            c = a @ b / np.linalg.norm(a) / np.linalg.norm(b)
            if np.degrees(np.arccos(np.clip(c, -1, 1))) > split:
                pr.append(p.copy())
    a = np.linspace(0, 2 * np.pi, n + 1)
    P = []
    U = []
    for k, (r, z) in enumerate(pr):
        P.append(np.stack([r * np.cos(a), r * np.sin(a), np.full(n + 1, z)], 1))
        U.append(np.stack([a / (2 * np.pi) * 4, np.full(n + 1, k * 0.05)], 1))
    F = []
    for k in range(len(pr) - 1):
        if np.allclose(pr[k], pr[k + 1]):
            continue
        for j in range(n):
            q = [k * (n + 1) + j, k * (n + 1) + j + 1, (k + 1) * (n + 1) + j + 1, (k + 1) * (n + 1) + j]
            if pr[k][0] < 1e-6:
                q = [q[0], q[2], q[3]]
            elif pr[k + 1][0] < 1e-6:
                q = [q[0], q[1], q[2]]
            F.append(q)
    P = np.concatenate(P)
    if axis is not None:
        P = P @ np.stack(axis, 0)
    m.add(P, F, np.concatenate(U))


def flat(m, V, F, UVs=None):
    """add faces with split vertices (faceted)"""
    for f in F:
        m.add([V[i] for i in f], [list(range(len(f)))])


def bevelbox(m, x, y, zc, L, Wd, H, b, rot=0, taper=1.0):
    """bar along local y with faceted top"""
    P = []
    for ys in (-1, 1):
        w_ = Wd * (1 if ys < 0 else taper)
        P += [
            (-w_ / 2, ys * L / 2, 0),
            (-w_ / 2, ys * L / 2, H - b),
            (-w_ / 2 + b, ys * (L / 2 - b), H),
            (w_ / 2 - b, ys * (L / 2 - b), H),
            (w_ / 2, ys * L / 2, H - b),
            (w_ / 2, ys * L / 2, 0),
        ]
    P = np.array(P)
    c, s_ = np.cos(rot), np.sin(rot)
    P = np.stack([P[:, 0] * c - P[:, 1] * s_ + x, P[:, 0] * s_ + P[:, 1] * c + y, P[:, 2] + zc], 1)
    F = [
        [0, 6, 7, 1],
        [1, 7, 8, 2],
        [2, 8, 9, 3],
        [3, 9, 10, 4],
        [4, 10, 11, 5],
        [1, 2, 3, 4, 5, 0],
        [6, 11, 10, 9, 8, 7],
    ]
    F = [f[::-1] for f in F]
    c0 = P.mean(0)
    for f in F:
        n = np.cross(P[f[1]] - P[f[0]], P[f[2]] - P[f[0]])
        if n @ (P[f].mean(0) - c0) < 0:
            f = f[::-1]
        m.add(P[f], [list(range(len(f)))])


def tube(m, path, sec, close=False, up=None, cap=True, uvs=(1, 1)):
    """sweep section (k,2) along path (n,3) with given up normals"""
    path = np.asarray(path)
    n = len(path)
    t = np.gradient(path, axis=0) if not close else np.roll(path, -1, 0) - np.roll(path, 1, 0)
    t /= np.linalg.norm(t, axis=1, keepdims=True)
    k = len(sec if np.ndim(sec) == 2 else sec[0])
    P = []
    U = []
    L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(path, axis=0), axis=1))]
    for i in range(n):
        u = up[i] - t[i] * (up[i] @ t[i])
        u /= np.linalg.norm(u)
        s_ = np.cross(t[i], u)
        S = sec if np.ndim(sec) == 2 else sec[i]
        S = np.r_[S, S[:1]]
        P.append(path[i] + np.outer(S[:, 0], s_) + np.outer(S[:, 1], u))
        U.append(np.stack([np.linspace(0, 1, k + 1) * uvs[0], np.full(k + 1, L[i] * uvs[1])], 1))
    F = []
    N = n if close else n - 1
    for i in range(N):
        a, b = i * (k + 1), ((i + 1) % n) * (k + 1)
        for j in range(k):
            F.append([a + j, a + j + 1, b + j + 1, b + j])
    if cap and not close:
        F += [list(range(k))[::-1], [(n - 1) * (k + 1) + j for j in range(k)]]
    P = np.concatenate(P)
    f = F[len(F) // 2]
    m.add(P, F, np.concatenate(U))


def rrect(w_, h_, r, n=4):
    o = []
    for cx, cy, a0 in (
        (w_ / 2 - r, h_ / 2 - r, 0),
        (-w_ / 2 + r, h_ / 2 - r, 90),
        (-w_ / 2 + r, -h_ / 2 + r, 180),
        (w_ / 2 - r, -h_ / 2 + r, 270),
    ):
        for a in np.radians(np.linspace(a0, a0 + 90, n)):
            o.append((cx + r * np.cos(a), cy + r * np.sin(a)))
    return np.array(o)


def build():
    d = pickle.load(open(W + "stage0.pkl", "rb"))
    wt = d["watch"]
    Rw = np.array(wt["R"])
    c0 = np.array(wt["caseback"])
    pol, bru, dial, glass, strap, thread = M(), M(), M(), M(), M(), M()
    hands = {k: M() for k in "hms"}
    # case: polished chamfers, brushed flank and top ring
    lathe(bru, [(0, 0), (16.6, 0)])
    lathe(pol, [(16.6, 0), (17.6, 0.35), (18.2, 1.0)])
    lathe(pol, [(18.2, 1.0), (18.9, 1.35), (19.35, 2.0)], 160)
    lathe(bru, [(19.35, 2.0), (19.5, 2.6), (19.5, 5.0)], 160)
    lathe(pol, [(19.5, 5.0), (19.42, 5.12), (18.95, 5.65)], 160)
    lathe(bru, [(18.95, 5.65), (18.35, 5.75)], 160)
    lathe(
        pol,
        [(18.35, 5.75), (18.3, 6.25), (18.05, 6.55), (17.45, 7.0), (17.1, 7.12), (16.95, 7.05), (16.95, 6.6)],
        160,
    )
    lathe(bru, [(16.95, 6.62), (16.7, 6.55), (15.95, 5.0)], 160)  # rehaut
    # crystal: domed sapphire, slim edge
    r = np.linspace(16.92, 0, 14)
    dome = 7.15 + 1.55 * (1 - (r / 16.92) ** 2) ** 1.0
    lathe(glass, [(16.92, 6.6), (16.92, 7.0)] + [(max(a, 0), b) for a, b in zip(r * 0.992, dome)], 128, 60)
    # lugs
    for sx in (-1, 1):
        for sy in (-1, 1):
            t = np.linspace(0, 1, 13)
            y = 15.2 + t * 8.3
            z = 3.55 - 0.35 * t - 3.0 * t**2.1
            path = np.stack([np.full(13, sx * 11.75), sy * y, z], 1)
            up = np.stack([0 * t, sy * (0.05 + 0.8 * t**1.5), np.ones(13)], 1)
            w_ = 3.3 - 0.75 * t
            h_ = 3.5 - 1.6 * t**1.4
            secs = []
            for a, b in zip(w_, h_):
                e = 0.42
                secs.append(
                    np.array(
                        [
                            (a / 2, -b / 2),
                            (a / 2, b / 2 - e),
                            (a / 2 - e, b / 2),
                            (-a / 2 + e, b / 2),
                            (-a / 2, b / 2 - e),
                            (-a / 2, -b / 2),
                        ]
                    )
                )
            # faceted sweep: separate strips so chamfers stay crisp
            for j in range(6):
                P = []
                U = []
                for i in range(13):
                    tg = np.gradient(path, axis=0)[i]
                    tg /= np.linalg.norm(tg)
                    u = up[i] - tg * (up[i] @ tg)
                    u /= np.linalg.norm(u)
                    s_ = np.cross(tg, u)
                    for q in (secs[i][j], secs[i][(j + 1) % 6]):
                        P.append(path[i] + s_ * q[0] + u * q[1])
                        U.append((t[i] * 0.4, 0.1 * j))
                F = [[2 * i, 2 * i + 1, 2 * i + 3, 2 * i + 2] for i in range(12)]
                (pol if j in (1, 3) else bru).add(P, F, U)
            e = [path[-1]]
            tg = path[-1] - path[-2]
            tg /= np.linalg.norm(tg)
            u = up[-1] - tg * (up[-1] @ tg)
            u /= np.linalg.norm(u)
            s_ = np.cross(tg, u)
            pol.add([path[-1] + s_ * q[0] + u * q[1] for q in secs[-1]], [list(range(6))])
        # crown side handled below
    # crown on +X (3 h), axis X
    ax = [np.array([0, 1.0, 0]), np.array([0, 0, 1.0]), np.array([1.0, 0, 0])]
    o = np.array([0, 0, 3.75])
    cm = M()
    lathe(cm, [(1.6, 19.2), (1.6, 20.2)], 32, 25, ax)
    lathe(cm, [(0, 23.45), (2.0, 23.35), (2.75, 23.0)][::-1], 48, 25, ax)
    nk = 36
    for a in range(nk):
        a0, a1, a2 = [2 * np.pi * (a + x) / nk for x in (0, 0.5, 1)]
        for r0, r1, b0, b1 in ((2.72, 3.08, a0, a1), (3.08, 2.72, a1, a2)):
            q = np.array(
                [
                    [r0 * np.cos(b0), r0 * np.sin(b0), 20.3],
                    [r1 * np.cos(b1), r1 * np.sin(b1), 20.3],
                    [r1 * np.cos(b1), r1 * np.sin(b1), 22.95],
                    [r0 * np.cos(b0), r0 * np.sin(b0), 22.95],
                ]
            ) @ np.stack(ax, 0)
            cm.add(q, [[0, 1, 2, 3]])
            q = np.array(
                [
                    [0, 0, 20.3],
                    [r0 * np.cos(b0), r0 * np.sin(b0), 20.3],
                    [r1 * np.cos(b1), r1 * np.sin(b1), 20.3],
                ]
            ) @ np.stack(ax, 0)
            cm.add(q, [[2, 1, 0]])
            q = np.array(
                [
                    [2.7 * np.cos(b0), 2.7 * np.sin(b0), 23.0],
                    [r0 * np.cos(b0), r0 * np.sin(b0), 22.95],
                    [r1 * np.cos(b1), r1 * np.sin(b1), 22.95],
                    [2.7 * np.cos(b1), 2.7 * np.sin(b1), 23.0],
                ]
            ) @ np.stack(ax, 0)
            cm.add(q, [[0, 1, 2, 3]])
    P, T, U = cm.get()
    pol.add(P + o, T.tolist(), U)
    # dial with uv = planar
    a = np.linspace(0, 2 * np.pi, 97)[:-1]
    rr = [0, 5, 10, 14.5, 16]
    P = [(0, 0, 5.0)] + [(r_ * np.cos(b), r_ * np.sin(b), 5.0) for r_ in rr[1:] for b in a]
    P = np.array(P)
    F = [[0, 1 + j, 1 + (j + 1) % 96] for j in range(96)] + [
        [1 + k * 96 + j, 1 + (k + 1) * 96 + j, 1 + (k + 1) * 96 + (j + 1) % 96, 1 + k * 96 + (j + 1) % 96]
        for k in range(3)
        for j in range(96)
    ]
    dial.add(P, F, P[:, :2] / 32.4 + 0.5)
    # applied indices
    for h_ in range(12):
        th = np.pi / 2 - h_ * np.pi / 6
        L_ = 4.3 if h_ % 3 else 5.0
        for off in ((-0.72, 0.72) if h_ == 0 else (0,)):
            r_ = 13.6 - L_ / 2
            bevelbox(
                pol,
                r_ * np.cos(th) - off * np.sin(th),
                r_ * np.sin(th) + off * np.cos(th),
                5.0,
                L_,
                1.05 if h_ else 0.95,
                0.62,
                0.30,
                th - np.pi / 2,
            )

    # hands: dauphine-baton with a centre ridge, polished; local y toward 12
    def hand(m, L_, tail, wb, wt_, z, rh, pip=True):
        n = 9
        ys = np.linspace(-tail, L_, n)
        wd = np.interp(ys, [-tail, 0, L_ * 0.22, L_ * 0.94, L_], [wb * 0.55, wb * 0.7, wb, wt_, 0.06])
        H = 0.16
        for s_ in (-1, 1):
            P = []
            for y, q in zip(ys, wd):
                P += [(0, y, z + H), (s_ * q / 2, y, z + 0.05), (s_ * q / 2, y, z - 0.06)]
            P = np.array(P)
            for i in range(n - 1):
                for j in range(2):
                    f = [3 * i + j, 3 * i + j + 1, 3 * i + 3 + j + 1, 3 * i + 3 + j]
                    f = f[::-1] if s_ < 0 else f
                    m.add(P[f], [[0, 1, 2, 3]])
            f = [1, 2, -1, -2]
        lathe(m, [(rh, z - 0.08), (rh, z + 0.14), (rh * 0.8, z + 0.2), (0, z + 0.2)], 40)

    zh = wt["handHeights"]
    hand(hands["h"], 9.3, 2.6, 1.55, 0.75, zh["h"] * 1e3, 1.35)
    hand(hands["m"], 13.9, 3.0, 1.25, 0.5, zh["m"] * 1e3, 1.15)
    m = hands["s"]
    z = zh["s"] * 1e3
    for y0, y1, w0, w1 in ((-4.6, -1.2, 0.62, 0.5), (-1.2, 4, 0.26, 0.24), (4, 14.6, 0.24, 0.13)):
        bevelbox(m, 0, (y0 + y1) / 2, z - 0.05, y1 - y0, w0, 0.12, 0.04, 0, w1 / w0)
    lathe(m, [(0.8, z - 0.1), (0.8, z + 0.12), (0.6, z + 0.22), (0, z + 0.25)], 32)
    # ---- strap follows the real wrist section
    h = pickle.load(open(W + "hand_mesh.pkl", "rb"))
    S = ((h["V"] - c0) @ Rw) * 1000
    g = Grid(S, tri(h["F"]), 5.0)
    cen = np.array([0, 0, -24.0])
    an = np.linspace(0, 2 * np.pi, 181)[:-1]
    R_ = []
    for x in np.linspace(-10, 10, 9):
        t, _, _ = g.ray(np.tile(cen + [x, 0, 0], (180, 1)), np.stack([0 * an, np.sin(an), np.cos(an)], 1), 90)
        R_.append(t)
    rad = np.nanpercentile(np.array(R_), 88, axis=0) + 0.15
    from scipy.ndimage import gaussian_filter1d as gf

    rad = gf(rad, 3.5, mode="wrap")

    # start points: spring bars
    def side(sg):
        # angle from +Z toward sg*Y; strap leaves the bar, joins the wrist curve
        a_ = np.linspace(0, np.pi, 400)
        r_ = np.interp(np.where(sg > 0, a_, 2 * np.pi - a_), np.r_[an, 2 * np.pi], np.r_[rad, rad[0]])
        cur = np.stack([0 * a_, sg * r_ * np.sin(a_), cen[2] + r_ * np.cos(a_)], 1)
        bar = np.array([0, sg * 21.6, 1.05])
        k = (
            np.argmax(np.abs(cur[:, 1]) > np.abs(bar[1]) + 0.8)
            if (np.abs(cur[:, 1]) > np.abs(bar[1]) + 0.8).any()
            else 80
        )
        k = max(k, 70)
        w0 = np.array([0, sg * 18.9, 2.2])
        pts = np.concatenate([[w0, (w0 + bar) / 2 + [0, sg * 0.1, 0.25], bar], cur[k + 25 :]])
        tck, _ = splprep(pts.T, s=0.6, k=3)
        q = np.array(splev(np.linspace(0, 1, 600), tck)).T
        return q

    A, Bq = side(1), side(-1)  # A: 12 h side (ulnar) short with buckle; Bq: 6 h side, long, passes over

    def arc(q):
        return np.r_[0, np.cumsum(np.linalg.norm(np.diff(q, axis=0), axis=1))]

    sA, sB = arc(A), arc(Bq)
    totA, totB = sA[-1], sB[-1]
    buck = totA - 13.0
    print(
        "strap half lengths mm",
        totA,
        totB,
        "wrist girth",
        sum(np.linalg.norm(np.diff(np.c_[rad * np.sin(an), rad * np.cos(an)], axis=0), axis=1)),
    )

    def lift(q, s0):
        return np.interp(s0, arc(q), np.arange(len(q)))

    def nor(q):
        t = np.gradient(q, axis=0)
        t /= np.linalg.norm(t, axis=1, keepdims=True)
        n = np.cross(np.array([1.0, 0, 0]), t)
        n *= np.sign((n * (q - cen)).sum(1))[:, None]
        return n

    def piece(q, s0, s1, off, wf, hf, n, uoff):
        s = np.linspace(s0, s1, n)
        a_ = arc(q)
        C = np.stack([np.interp(s, a_, q[:, k]) for k in range(3)], 1)
        N_ = nor(q)
        Nn = np.stack([np.interp(s, a_, N_[:, k]) for k in range(3)], 1)
        Nn /= np.linalg.norm(Nn, axis=1, keepdims=True)
        wd, ht = wf(s), hf(s)
        C = C + Nn * (ht / 2 + off(s))[:, None]
        return s, C, Nn, wd, ht

    def leather(C, Nn, wd, ht, tip=0.0):
        K = 10
        xs = np.concatenate([np.linspace(-1, 1, K + 1), np.linspace(1, -1, 5)[0:]])
        P = []
        U = []
        n = len(C)
        L_ = arc(C)
        wd = wd.copy()
        for i in range(n):
            w_ = wd[i] / 2
            e = np.linspace(-1, 1, 13)
            top = (
                np.where(np.abs(e) > 0.93, -0.30, 0)
                + (0.18 * (1 - np.clip((np.abs(e) - 0.55) / 0.25, 0, 1)))
                - np.where((np.abs(e) > 0.75) & (np.abs(e) < 0.86), 0.13, 0)
            )
            r_ = []
            for x, tz in zip(e, top):
                r_.append(C[i] + [x * w_, 0, 0] + Nn[i] * (ht[i] / 2 + tz))
            U += [((x * w_ + 12) / 60, L_[i] / 60) for x in e]
            for x in (1.0, 0.5, -0.5, -1.0):
                r_.append(C[i] + [x * (w_ - 0.12), 0, 0] - Nn[i] * ht[i] / 2)
                U.append(((x * w_ + 40) / 60, L_[i] / 60))
            P += r_
        m_ = 17
        F = [
            [i * m_ + j, i * m_ + (j + 1) % m_, (i + 1) * m_ + (j + 1) % m_, (i + 1) * m_ + j]
            for i in range(n - 1)
            for j in range(m_)
        ]
        F += [list(range(m_)), [(n - 1) * m_ + j for j in range(m_)][::-1]]
        P = np.array(P)
        f = F[3 * m_ + 5]
        nn = np.cross(P[f[1]] - P[f[0]], P[f[2]] - P[f[0]])
        if nn @ Nn[3] < 0:
            F = [f[::-1] for f in F]
        strap.add(P, F, U)

    def stitch(C, Nn, wd, ht, pitch=3.0, ends=(3.0, 3.0)):
        s = arc(C)
        n = int((s[-1] - ends[0] - ends[1]) / pitch)
        for sg in (-1, 1):
            for i in range(n):
                sc = ends[0] + (i + 0.5) * pitch
                g_ = lambda A_, x: np.array([np.interp(x, s, A_[:, k]) for k in range(3)])
                p, q = g_(C, sc - pitch * 0.36), g_(C, sc + pitch * 0.36)
                N_ = g_(Nn, sc)
                w_ = np.interp(sc, s, wd)
                hh_ = np.interp(sc, s, ht)
                ce = []
                for t in np.linspace(0, 1, 5):
                    ce.append(
                        p * (1 - t)
                        + q * t
                        + np.array([sg * (w_ / 2 - 1.9), 0, 0])
                        + N_ * (hh_ / 2 - 0.16 + 0.20 * np.sin(np.pi * t))
                    )
                a_ = np.linspace(0, 2 * np.pi, 7)[:-1]
                rr_ = 0.26 * np.array([0.55, 0.95, 1, 0.95, 0.55])[:, None]
                sec = [np.stack([np.cos(a_) * r_, np.sin(a_) * r_], 1) for r_ in rr_]
                tube(thread, ce, sec, up=np.tile(N_, (5, 1)))

    wfA = lambda s: np.interp(s, [0, totA], [19.7, 16.4])
    hfA = lambda s: np.interp(s, [0, 4, 14, 45, totA], [2.6, 4.2, 3.4, 2.3, 2.0])
    zero = lambda s: 0 * s + 0.15
    s, C, Nn, wd, ht = piece(A, 0, buck - 1.5, zero, wfA, hfA, 56, 0)
    leather(C, Nn, wd, ht)
    stitch(C, Nn, wd, ht, ends=(5, 4))
    # long side: rises over the short piece beyond the buckle
    ext = 24.0
    q2 = np.concatenate([Bq, A[::-1][3:]])
    tck, _ = splprep(q2[::6].T, s=2.0, k=3)
    q2 = np.array(splev(np.linspace(0, 1, 900), tck)).T
    sj = totB + (totA - buck)
    offL = lambda s: 0.15 + ss(sj - 9, sj + 1.5, s) * (2.55)
    wfB = lambda s: np.interp(
        s, [0, totB, sj + ext - 7, sj + ext - 3, sj + ext - 1, sj + ext], [19.7, 16.4, 15.8, 13.8, 9.5, 5.0]
    )
    hfB = lambda s: np.interp(s, [0, 4, 14, 45, totB + 99], [2.6, 4.2, 3.4, 2.2, 1.9])
    s, C, Nn, wd, ht = piece(q2, 0, sj + ext, offL, wfB, hfB, 92, 0)
    leather(C, Nn, wd, ht)
    stitch(C, Nn, wd, ht, ends=(5, 7))
    # punched holes: dark recessed discs with a rim
    a_ = arc(C)
    for sh in np.arange(sj - 20, sj + 16, 6.5):
        if abs(sh - sj) < 2:
            continue
        p = np.array([np.interp(sh, s, C[:, k]) for k in range(3)])
        N_ = np.array([np.interp(sh, s, Nn[:, k]) for k in range(3)])
        y_ = np.cross(N_, [1.0, 0, 0])
        tmp = M()
        lathe(
            tmp,
            [(0.95, 0), (0.88, -0.05), (0.80, -0.35), (0, -0.5)][::-1],
            14,
            60,
            [np.array([1.0, 0, 0]), y_, N_],
        )
        P, T, U = tmp.get()
        strap.add(
            P + p + N_ * (np.interp(sh, s, ht) / 2 + 0.205), T.tolist(), np.full((len(P), 2), [0.985, 0.985])
        )
    # loops (keepers)
    for sk in (sj + 7.5, sj + 17.0):
        k = np.argmin(abs(s - sk))
        w_, p, N_ = 16.9, C[k] - Nn[k] * 1.35, Nn[k]
        y_ = np.cross(N_, [1.0, 0, 0])
        rr_ = rrect(w_ + 1.6, 6.9, 1.3, 5)
        path = np.array([p + np.array([1.0, 0, 0]) * a + N_ * b for a, b in rr_])
        up = np.array([np.array([1.0, 0, 0]) * a / ((w_ + 1.6) / 2) ** 2 * 6 + N_ * b / 3.45 for a, b in rr_])
        sec = np.array([(-2.3, -0.45), (2.3, -0.45), (2.3, 0.3), (1.9, 0.5), (-1.9, 0.5), (-2.3, 0.3)])
        tube(strap, path, sec, close=True, up=up, uvs=(0.1, 1 / 60))
    # pin buckle
    k = np.argmin(abs(s - sj))
    p, N_ = C[k] - Nn[k] * 0.95, Nn[k]
    y_ = np.cross(N_, [1.0, 0, 0])
    y_ = y_ * np.sign(y_ @ (C[k + 3] - C[k]))
    rr_ = rrect(20.6, 11.5, 2.4, 6)
    path = np.array(
        [
            p
            + np.array([1.0, 0, 0]) * a
            - y_ * (b - 3.2)
            + N_ * (1.0 * np.cos(np.clip(a / 10.3, -1, 1) * 1.2) + 0.55)
            for a, b in rr_
        ]
    )
    sec = rrect(1.7, 1.7, 0.55, 4)
    tube(pol, path, sec, close=True, up=np.tile(N_, (len(path), 1)))
    tg = np.array(
        [
            p
            - y_ * (-7.3) * (-1) * 0
            + (-y_) * (t * 11.4 - 8.2) * -1
            + N_ * (1.3 + 2.0 * np.sin(np.pi * min(1, t * 1.02)))
            for t in np.linspace(0, 1, 10)
        ]
    )
    tube(
        pol,
        tg,
        [rrect(1.5 - 0.5 * t, 0.95 - 0.25 * t, 0.3, 3) for t in np.linspace(0, 1, 10)],
        up=np.tile(N_, (10, 1)),
    )
    out = {}
    for k, m in dict(
        watch_metal=pol,
        watch_brushed=bru,
        watch_dial=dial,
        watch_glass=glass,
        watch_strap=strap,
        watch_thread=thread,
        watch_hand_h=hands["h"],
        watch_hand_m=hands["m"],
        watch_hand_s=hands["s"],
    ).items():
        P, T, U = m.get()
        N = vnormals(P, T)
        out[k] = dict(P=P, T=T, N=N, U=U)
    # orient closed shells outward per connected component
    import scipy.sparse as sp
    from scipy.sparse.csgraph import connected_components

    for k, o_ in out.items():
        P, T = o_["P"], o_["T"]
        _, inv = np.unique(np.round(P, 4), axis=0, return_inverse=True)
        inv = inv.ravel()
        g_ = sp.coo_matrix(
            (np.ones(2 * len(T)), (np.r_[inv[T[:, 0]], inv[T[:, 0]]], np.r_[inv[T[:, 1]], inv[T[:, 2]]])),
            (inv.max() + 1,) * 2,
        )
        nc, lab = connected_components(g_, False)
        lt = lab[inv[T[:, 0]]]
        cc = (
            np.stack([np.bincount(lt, P[T].mean(1)[:, j], nc) for j in range(3)], 1)
            / np.maximum(np.bincount(lt, minlength=nc), 1)[:, None]
        )
        q = P[T] - cc[lt][:, None]
        vol = np.bincount(lt, np.einsum("ij,ij->i", q[:, 0], np.cross(q[:, 1], q[:, 2])), nc)
        o_["comp"] = nc
        fl = (vol < 0)[lt]
        if k in ("watch_dial", "watch_glass", "watch_metal", "watch_brushed"):
            continue
        if k.startswith("watch_hand"):
            continue
        T[fl] = T[fl][:, ::-1]
        o_["N"] = vnormals(P, T)
    tot = 0
    for k, o_ in out.items():
        print(k, len(o_["T"]), "tris", o_["comp"])
        tot += len(o_["T"])
    print("watch tris", tot)
    pickle.dump(dict(parts=out, R=Rw, c=c0), open(W + "watch.pkl", "wb"))


def dial_tex(n=2048):
    from PIL import Image, ImageDraw

    im = Image.new("RGB", (n, n), (236, 231, 220))
    a = np.asarray(im).astype("f4") / 255
    y, x = np.mgrid[0:n, 0:n]
    x = (x + 0.5) / n - 0.5
    y = 0.5 - (y + 0.5) / n
    r = np.hypot(x, y) * 32.4
    rng = np.random.default_rng(3)
    from scipy.ndimage import gaussian_filter

    g = gaussian_filter(rng.standard_normal((n, n)).astype("f4"), 1.4)
    g /= g.std()
    a *= (1 + 0.012 * g)[..., None]
    a *= (1 - 0.10 * np.clip(r / 16, 0, 1) ** 4)[..., None]
    big = Image.new("L", (n * 2, n * 2), 0)
    D_ = ImageDraw.Draw(big)
    s = 2 * n / 32.4
    c = n
    for k in range(60):
        t = np.radians(90 - 6 * k)
        r0, r1, w_ = (14.0, 15.35, 0.24) if k % 5 == 0 else (14.45, 15.35, 0.11)
        D_.line(
            [
                (c + s * r0 * np.cos(t), c - s * r0 * np.sin(t)),
                (c + s * r1 * np.cos(t), c - s * r1 * np.sin(t)),
            ],
            fill=255,
            width=max(int(w_ * s), 1),
        )
    for rr in (15.35, 14.45):
        D_.ellipse([c - rr * s, c - rr * s, c + rr * s, c + rr * s], outline=255, width=int(0.07 * s))
    ink = np.asarray(big.resize((n, n), Image.LANCZOS)).astype("f4") / 255
    a = a * (1 - ink[..., None]) + np.array([0.085, 0.09, 0.10]) * ink[..., None]
    Image.fromarray((np.clip(a, 0, 1) * 255).astype("u1")).resize((1024, 1024), Image.LANCZOS).save(
        OUT + "body_dial_albedo.webp", quality=94
    )


if __name__ == "__main__":
    build()
    dial_tex()
