"""Displace, build weights and final uv regions for the hand. Output hand_mesh.pkl"""

from hand_field import *
from subd import *
import scipy.sparse as sp

g = pickle.load(open(W + "hand_geo.pkl", "rb"))
d = pickle.load(open(W + "stage0.pkl", "rb"))
bones = json.load(open(OUT + "bones.json"))
bi = {b["name"]: i for i, b in enumerate(bones)}
V, F, B, w = g["V"], g["F"], g["B"], g["w"]
A = g["A"]
J = setup()
T = tri(F)
# the base mesh wrist is almost circular; flatten the palm side to a natural 57 x 47 mm section
_q = (V - w) @ B * 1000
_el = (np.array(d["hd"]["lowerarm_l"]) - w) @ B * 1000
_ax = -_el / np.linalg.norm(_el)
_c = np.outer(_q @ _ax, _ax)
_r = _q - _c
_w = ss(-150, -60, _q[:, 1]) * (1 - ss(-18, 14, _q[:, 1]))
_p = np.array([0, 0, 1.0]) - _ax * _ax[2]
_p /= np.linalg.norm(_p)
_d = _r @ _p
V = V + np.outer(np.where(_d < 0, -0.20 * _d * _w, 0), _p) / 1000 @ B.T
share = np.stack([A[:, [bi[f"{f}_0{i}_l"] for i in (1, 2, 3)]].sum(1) for f in FN], 1)
q = (V - w) @ B * 1000
n = vnormals(V, T) @ B
# spread neighbour smoothing operator
E = np.unique(np.sort(np.concatenate([F[:, [0, 1]], F[:, [1, 2]], F[:, [2, 3]], F[:, [3, 0]]]), 1), axis=0)
nv = len(V)
Ad = sp.csr_matrix((np.ones(2 * len(E)), (np.r_[E[:, 0], E[:, 1]], np.r_[E[:, 1], E[:, 0]])), (nv, nv))
Sm = sp.diags(1 / np.maximum(np.asarray(Ad.sum(1)).ravel(), 1)) @ Ad
# finger membership: Voronoi-like from MakeHuman sums, sharpened
sh = share / np.maximum(share.sum(1, keepdims=True), 0.35)
f_ = field(q, n, sh, J, fine=False)
V2 = V + (n * (f_["low"] + 0.0 * f_["hi"])[:, None] / 1000) @ B.T
# ---- weights
Wt = np.zeros((nv, len(bones)))
y = q[:, 1]
elb = J["elbow"]
axs = -elb / np.linalg.norm(elb)
s = (q - elb) @ axs
Lf = np.linalg.norm(elb)
wh = ss(Lf - 19, Lf + 11, s)
wu = 1 - ss(-32, 30, s)
hand = np.ones(nv)
lat = []
for f in FN[1:]:
    p0 = J[f]["p"][0]
    a = p0 * np.array([0.35, 0.35, 0.35])
    e = (p0 - a) / np.linalg.norm(p0 - a)
    r = q - p0
    r = r - np.outer(r @ e, e)
    lat.append(np.exp(-((r @ np.array([1.0, 0, 0])) ** 2) / (2 * 6.0**2)))
lat = np.array(lat).T
lat /= lat.sum(1, keepdims=True) + 1e-9
tot = sh.sum(1)
fs = np.zeros((nv, 5))
memb = np.clip((sh[:, 1:].sum(1)) * 1.0, 0, 1)
own = sh[:, 1:] / np.maximum(sh[:, 1:].sum(1, keepdims=True), 1e-9)
k = ss(0.35, 0.85, memb)[:, None]
fs[:, 1:] = own * k + lat * (1 - k)
fs[:, 1:] *= (1 - ss(0.12, 0.6, sh[:, 0]))[:, None]  # finger knuckle falloff must never reach thumb skin
for i, f in enumerate(FN):
    jf = J[f]["jf"]
    u = [(q - o) @ yy for o, x, yy, z in jf]
    pal = 1 - ss(-0.3, 0.3, -(n @ jf[0][3]))
    if f == "thumb":
        p = J[f]["p"]
        e = p[1] - p[0]
        t = np.clip(((q - p[0]) @ e) / (e @ e), 0, 1)
        di = np.linalg.norm(q - p[0] - t[:, None] * e, axis=1)
        m0 = (
            ss(-16, 20, u[0])
            * np.maximum(1 - ss(13, 30, di), np.clip(sh[:, 0], 0, 1))
            * (1 - np.clip(sh[:, 1:].sum(1) * 1.3, 0, 1))
        )
        m1 = ss(-8, 8, u[1]) * ss(
            0.2, 0.7, np.maximum(sh[:, 0], 1 - ss(10, 17, np.linalg.norm(q - p[1], axis=1)))
        )
        m2 = ss(-6, 6, u[2]) * ss(0.3, 0.8, sh[:, 0])
        m0 = np.maximum(m0, m1)
    else:
        m0 = ss(-9, 10, u[0] - 5 * pal) * fs[:, i]
        m1 = ss(-6, 6, u[1]) * ss(0.3, 0.8, sh[:, i])
        m2 = ss(-4.8, 4.8, u[2]) * ss(0.3, 0.8, sh[:, i])
    fs[:, i] = m0
    for j, v in ((1, m0 * (1 - m1)), (2, m0 * m1 * (1 - m2)), (3, m0 * m1 * m2)):
        Wt[:, bi[f"{f}_0{j}_l"]] = v
ft = Wt.sum(1)
over = np.maximum(ft, 1)
Wt /= over[:, None]
ft = Wt.sum(1)
Wt[:, bi["hand_l"]] = 1 - ft
Wt *= wh[:, None]
Wt[:, bi["lowerarm_l"]] = (1 - wh) * (1 - wu)
Wt[:, bi["upperarm_l"]] = (1 - wh) * wu
for _ in range(5):
    Wt = 0.4 * Wt + 0.6 * (Sm @ Wt)
np.savez_compressed(W + "hand_dbg.npz", Wt=Wt)
from bake import weld

h = dict(g, V0=V, V=V2, n0=n, share=sh, Wt=Wt, low=f_["low"])
isl = h["isl"]
u = h["uv"].copy()
ih = np.bincount(isl).argmax()
hand = isl == ih


def norm(m, rotfit, x0, x1, y0, y1):
    a = u[m].reshape(-1, 2)
    lo, hi = a.min(0), a.max(0)
    s = min((x1 - x0) / (hi[0] - lo[0]), (y1 - y0) / (hi[1] - lo[1]))
    u[m] = (u[m] - lo) * s + [x0, y0]
    return s


print("scales", norm(hand, 0, 0.004, 0.775, 0.004, 0.996), norm(~hand, 0, 0.004, 0.996, 0.004, 0.996))
h["uvf"] = u
vsrc, uvv, Fw = weld(F, u)
hf = {}
h.update(vsrc=vsrc, uvw=uvv, Fw=Fw, hand=hand)
pickle.dump(h, open(W + "hand_mesh.pkl", "wb"))

print("low range", f_["low"].min(), f_["low"].max(), "bind joints>4", ((Wt > 0.01).sum(1) > 4).sum())
