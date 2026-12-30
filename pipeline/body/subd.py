"""Catmull-Clark (vertex data generic) via sparse matrices; keeps per-corner uv separately."""

import numpy as np, scipy.sparse as sp


def catmull(nv, F, sharp_boundary=True):
    """F list of polys. returns S (nv2 x nv sparse), quads"""
    F = [list(f) for f in F]
    ne = {}
    ef = []
    for fi, f in enumerate(F):
        for a, b in zip(f, f[1:] + f[:1]):
            k = (min(a, b), max(a, b))
            if k not in ne:
                ne[k] = len(ne)
                ef.append([])
            ef[ne[k]].append(fi)
    E = np.array(list(ne))
    nf = len(F)
    n_e = len(E)
    r = np.concatenate([[i] * len(f) for i, f in enumerate(F)])
    c = np.concatenate(F)
    w = np.concatenate([[1 / len(f)] * len(f) for f in F])
    Fm = sp.csr_matrix((w, (r, c)), (nf, nv))
    Em = sp.csr_matrix((np.full(2 * n_e, 0.5), (np.repeat(np.arange(n_e), 2), E.ravel())), (n_e, nv))
    bnd = np.array([len(x) != 2 for x in ef])
    r = np.concatenate([[i] * len(x) for i, x in enumerate(ef)])
    c = np.concatenate(ef)
    w = np.concatenate([[1 / len(x)] * len(x) for x in ef])
    EF = sp.csr_matrix((w, (r, c)), (n_e, nf)) @ Fm
    inn = sp.diags((~bnd).astype(float))
    Ep = inn @ (Em * 0.5 + EF * 0.5) + sp.diags(bnd.astype(float)) @ Em
    # vertex points
    vf = sp.csr_matrix(
        (
            np.ones(sum(map(len, F))),
            (np.concatenate(F), np.concatenate([[i] * len(f) for i, f in enumerate(F)])),
        ),
        (nv, nf),
    )
    ve = sp.csr_matrix((np.ones(2 * n_e), (E.ravel(), np.repeat(np.arange(n_e), 2))), (nv, n_e))
    n = np.asarray(ve.sum(1)).ravel()
    n1 = np.maximum(n, 1)
    nfv = np.maximum(np.asarray(vf.sum(1)).ravel(), 1)
    Vp = sp.diags(1 / n1 / nfv) @ vf @ Fm + sp.diags(2 / n1 / n1) @ ve @ Em + sp.diags((n1 - 3) / n1)
    bv = np.zeros(nv, bool)
    bv[E[bnd].ravel()] = True
    veb = ve @ sp.diags(bnd.astype(float))
    Vb = (
        sp.diags(np.full(nv, 0.5)) @ sp.eye(nv)
        + sp.diags(0.5 / np.maximum(np.asarray(veb.sum(1)).ravel(), 1)) @ veb @ Em
    )
    V = sp.diags((~bv).astype(float)) @ Vp + sp.diags(bv.astype(float)) @ Vb
    lone = (n == 0).astype(float)
    V = V + sp.diags(lone) - sp.diags(lone) @ V
    Q = []
    C = []
    # corner map: new quad corner -> (face, local corner info) for uv subdivision
    for fi, f in enumerate(F):
        m = len(f)
        for i in range(m):
            a, b, p = f[i], f[(i + 1) % m], f[i - 1]
            Q.append([a, nv + ne[(min(a, b), max(a, b))], nv + n_e + fi, nv + ne[(min(p, a), max(p, a))]])
            C.append((fi, i, m))
    return sp.vstack([V, Ep, Fm]).tocsr(), np.array(Q), C


def uv_catmull(FT_uv, C):
    """FT_uv list of (m,2) corner uvs: linear split; returns (nq,4,2)"""
    out = np.zeros((len(C), 4, 2))
    for q, (fi, i, m) in enumerate(C):
        u = FT_uv[fi]
        out[q] = [u[i], (u[i] + u[(i + 1) % m]) / 2, u.mean(0), (u[i] + u[i - 1]) / 2]
    return out


def tri(Q):
    Q = np.asarray(Q)
    return np.concatenate([Q[:, [0, 1, 2]], Q[:, [0, 2, 3]]])


def vnormals(P, T):
    n = np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]])
    N = np.zeros_like(P)
    for k in range(3):
        N += np.stack([np.bincount(T[:, k], n[:, j], len(P)) for j in range(3)], 1)
    return N / np.maximum(np.linalg.norm(N, axis=1, keepdims=True), 1e-12)
