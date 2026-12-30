"""Cloth driver around native.c: mesh cutting, constraint graph, posed simulation."""

from common import *
import native, ctypes as C
from native import Grid, L, p
from subd import vnormals, tri
import scipy.sparse as sp


def cut(V, T, g, extra=None, snap=0.28, attrs=()):
    """keep g<0. returns V,T, list(attrs), isnew boundary mask"""
    V = V.copy()
    g = g.copy()
    attrs = [a.copy() for a in attrs]
    E = np.unique(np.sort(np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]), 1), axis=0)
    cr = E[(g[E[:, 0]] < 0) != (g[E[:, 1]] < 0)]
    t = g[cr[:, 0]] / (g[cr[:, 0]] - g[cr[:, 1]])
    for (a, b), s in zip(cr, t):
        for i, j, q in ((a, b, s), (b, a, 1 - s)):
            if q < snap and g[i] != 0:
                V[i] = V[i] * (1 - q) + V[j] * q
                g[i] = 0
                for A in attrs:
                    A[i] = A[i] * (1 - q) + A[j] * q
                break
    nv = len(V)
    new = {}
    Vn = []
    An = [[] for _ in attrs]
    Tn = []

    def mid(a, b):
        k = (min(a, b), max(a, b))
        if k not in new:
            s = g[k[0]] / (g[k[0]] - g[k[1]])
            new[k] = nv + len(Vn)
            Vn.append(V[k[0]] * (1 - s) + V[k[1]] * s)
            for A, l in zip(attrs, An):
                l.append(A[k[0]] * (1 - s) + A[k[1]] * s)
        return new[k]

    gs = np.sign(np.where(np.abs(g) < 1e-12, 0, g))
    keep = (gs[T] <= 0).all(1) & (gs[T] < 0).any(1)
    mix = np.where((gs[T] < 0).any(1) & (gs[T] > 0).any(1))[0]
    for t_ in T[mix]:
        poly = []
        for i in range(3):
            a, b = int(t_[i]), int(t_[(i + 1) % 3])
            if gs[a] <= 0:
                poly.append(a)
            if gs[a] * gs[b] < 0:
                poly.append(mid(a, b))
        for i in range(1, len(poly) - 1):
            Tn.append([poly[0], poly[i], poly[i + 1]])
    T = np.concatenate([T[keep], np.array(Tn, int).reshape(-1, 3)])
    V = np.concatenate([V, np.array(Vn).reshape(-1, 3)])
    attrs = [np.concatenate([A, np.array(l).reshape((-1,) + A.shape[1:])]) for A, l in zip(attrs, An)]
    u, inv = np.unique(T, return_inverse=True)
    T = inv.reshape(-1, 3)
    V = V[u]
    attrs = [A[u] for A in attrs]
    T = T[(T[:, 0] != T[:, 1]) & (T[:, 1] != T[:, 2]) & (T[:, 2] != T[:, 0])]
    return V, T, attrs


def largest(V, T, attrs=()):
    n = len(V)
    g = sp.coo_matrix((np.ones(2 * len(T)), (np.r_[T[:, 0], T[:, 0]], np.r_[T[:, 1], T[:, 2]])), (n, n))
    k, l = sp.csgraph.connected_components(g, False)
    b = np.bincount(l).argmax()
    T = T[l[T[:, 0]] == b]
    u, inv = np.unique(T, return_inverse=True)
    return V[u], inv.reshape(-1, 3), [a[u] for a in attrs]


def loops(T):
    """ordered boundary loops"""
    e = np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]])
    s = set(map(tuple, e.tolist()))
    nx = {}
    for a, b in e.tolist():
        if (b, a) not in s:
            nx[a] = b
    out = []
    while nx:
        a = next(iter(nx))
        l = [a]
        while l[-1] in nx:
            l.append(nx.pop(l[-1]))
        out.append(l[:-1] if l[0] == l[-1] else l)
    return out


def adjacency(n, T):
    E = np.unique(np.sort(np.concatenate([T[:, [0, 1]], T[:, [1, 2]], T[:, [2, 0]]]), 1), axis=0)
    A = sp.csr_matrix((np.ones(2 * len(E)), (np.r_[E[:, 0], E[:, 1]], np.r_[E[:, 1], E[:, 0]])), (n, n))
    return E, A


class Cloth:
    def __init__(s, V, T, stretch=2e-7, bend=6e-3, shear=None):
        s.n = len(V)
        s.T = T
        E, A = adjacency(s.n, T)
        s.E = E
        em = {}
        for t in T.tolist():
            for i in range(3):
                em.setdefault((min(t[i], t[(i + 1) % 3]), max(t[i], t[(i + 1) % 3])), []).append(
                    t[(i + 2) % 3]
                )
        Bn = np.array([v for v in em.values() if len(v) == 2])
        Bn = Bn[Bn[:, 0] != Bn[:, 1]]
        # longer range bending for crisp, larger folds
        cons = np.concatenate([E, Bn])
        rest = np.linalg.norm(V[cons[:, 0]] - V[cons[:, 1]], axis=1)
        comp = np.concatenate([np.full(len(E), stretch), np.full(len(Bn), bend)])
        s.rest0 = rest.copy()
        s.nE = len(E)
        # greedy colouring
        col = np.zeros(len(cons), int)
        used = [0] * s.n
        for i, (a, b) in enumerate(cons.tolist()):
            m = used[a] | used[b]
            c = 0
            while m >> c & 1:
                c += 1
            col[i] = c
            used[a] |= 1 << c
            used[b] |= 1 << c
        o = np.argsort(col, kind="stable")
        s.ci = np.ascontiguousarray(cons[o], "i4")
        s.rest = rest[o].copy()
        s.comp = comp[o].copy()
        s.ncol = col.max() + 1
        s.cst = np.searchsorted(col[o], np.arange(s.ncol + 1)).astype("i4")
        s.isE = o < len(E)
        A2 = (A @ A + A).tocsr()
        s.nbst = A2.indptr.astype("i4").copy()
        s.nb = A2.indices.astype("i4").copy()
        s.w = np.ones(s.n)
        s.v = np.zeros((s.n, 3))
        s.x = V.copy()

    def crumple(s, V, base, amp, seed=5):
        """washed cloth never has uniform rest lengths: locally relaxed/shrunk areas keep small folds alive"""
        m = (V[s.ci[:, 0]] + V[s.ci[:, 1]]) / 2
        f = 1 + base + amp * (native.perlin(m, 9.0, seed, 2) + 0.5 * native.perlin(m, 26.0, seed + 5))
        s.rest = s.rest * f

    def tether(s, V, pin, slack=1.004):
        """long range attachments: geodesic upper bound on the distance to the nearest pinned vertex"""
        from scipy.sparse.csgraph import dijkstra

        l = np.linalg.norm(V[s.E[:, 0]] - V[s.E[:, 1]], axis=1)
        Bn = s.ci[~s.isE]
        lb = np.linalg.norm(V[Bn[:, 0]] - V[Bn[:, 1]], axis=1)
        e = np.concatenate([s.E, Bn])
        G = sp.csr_matrix((np.r_[l, lb], (e[:, 0], e[:, 1])), (s.n, s.n))
        pi = np.where(pin)[0]
        dd, _, src = dijkstra(G, False, pi, min_only=True, return_predecessors=True)
        f = np.where(~pin & np.isfinite(dd))[0]
        s.ci = np.ascontiguousarray(np.concatenate([s.ci, np.stack([src[f], f], 1)]), "i4")
        s.rest = np.r_[s.rest, dd[f] * slack]
        s.comp = np.r_[s.comp, np.full(len(f), -1e-9)]
        s.isE = np.r_[s.isE, np.zeros(len(f), bool)]
        s.cst = np.r_[s.cst, len(s.ci)].astype("i4")
        s.ncol += 1

    def run(
        s,
        B0,
        B1,
        BT,
        steps,
        iters=20,
        gap=0.003,
        fric=0.4,
        dt=1 / 100,
        damp=0.985,
        g=-0.25,
        th=0.0042,
        push=None,
        maxv=3.0,
        cs=0.014,
        nact=None,
    ):
        f = lambda a: np.ascontiguousarray(a, "f8")
        s.x = f(s.x)
        s.v = f(s.v)
        B0, B1 = f(B0), f(B1)
        BT = np.ascontiguousarray(BT, "i4")
        gr = np.array([0, g, 0.0])
        D = C.c_double
        pu = None if push is None else p(f(push))
        L.cloth(
            s.n,
            p(s.x),
            p(s.v),
            p(s.w),
            len(s.ci),
            p(s.ci),
            p(s.rest),
            p(s.comp),
            int(s.ncol),
            p(s.cst),
            len(B0),
            p(B0),
            p(B1),
            len(BT),
            p(BT),
            D(cs),
            D(gap),
            D(fric),
            D(dt),
            steps,
            iters,
            D(damp),
            p(gr),
            D(th),
            max(iters // 3, 1),
            None,
            p(s.nbst),
            p(s.nb),
            pu,
            D(maxv),
            len(BT) if nact is None else int(nact),
        )
