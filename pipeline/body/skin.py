"""Forward kinematics + linear blend skinning used for every review render (same maths as the engine)."""

from common import *


def rot(ax, deg):
    ax = np.asarray(ax, float)
    ax = ax / np.linalg.norm(ax)
    a = np.radians(deg)
    K = np.array([[0, -ax[2], ax[1]], [ax[2], 0, -ax[0]], [-ax[1], ax[0], 0]])
    return np.eye(3) + np.sin(a) * K + (1 - np.cos(a)) * K @ K


class Rig:
    def __init__(s, bones):
        s.b = bones
        s.n = [b["name"] for b in bones]
        s.i = {n: i for i, n in enumerate(s.n)}
        s.B = np.array([np.array(b["bindWorld"]).reshape(4, 4).T for b in bones])
        s.Bi = np.linalg.inv(s.B)
        s.par = [b["parent"] for b in bones]

    def pose(s, p, root=None):
        """p: {bone:[(axis_local,deg),...]} post-multiplied local rotations. Returns skin matrices, world matrices."""
        W = [None] * len(s.n)
        for i, b in enumerate(s.n):
            L = (s.Bi[s.par[i]] @ s.B[i]) if s.par[i] >= 0 else (s.B[i] if root is None else root @ s.B[i])
            r = np.eye(4)
            for ax, d in p.get(b, []):
                r[:3, :3] = r[:3, :3] @ rot(ax, d)
            L = L @ r
            W[i] = W[s.par[i]] @ L if s.par[i] >= 0 else L
        W = np.array(W)
        return W @ s.Bi, W


def lbs(M, P, J, Wt, N=None):
    A = np.einsum("vk,vkij->vij", Wt, M[J])
    q = np.einsum("vij,vj->vi", A[:, :3, :3], P) + A[:, :3, 3]
    if N is None:
        return q
    m = np.einsum("vij,vj->vi", A[:, :3, :3], N)
    return q, m / np.maximum(np.linalg.norm(m, axis=1, keepdims=True), 1e-9)
