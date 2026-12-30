"""Left hand + forearm surface: Catmull-Clark level 2 of the CC0 base mesh, dedicated UV layout, rebuilt weights."""

from common import *
from subd import *
import bpy
from PIL import Image

d = pickle.load(open(W + "stage0.pkl", "rb"))
P = d["P"]
bones = json.load(open(OUT + "bones.json"))
names = [b["name"] for b in bones]
bi = {n: i for i, n in enumerate(names)}
hd, tl, R = d["hd"], d["tl"], d["R"]
w = hd["hand_l"]
D = R["_dorsal_l"]
fw = R["hand_l"][:, 1]
D = D - fw * (D @ fw)
D /= np.linalg.norm(D)
B = np.stack([np.cross(fw, D), fw, D], 1)
el = hd["lowerarm_l"]
ax = R["lowerarm_l"][:, 1]
La = np.linalg.norm(w - el)
sel = [
    i
    for i, (f, g) in enumerate(zip(d["fv"], d["fg"]))
    if g == "body" and P[f, 0].mean() < -0.2 and (P[f].mean(0) - el) @ ax > -0.02 and P[f].mean(0)[1] > 0.7
]
# keep faces reachable (drop torso/legs)
sel = [i for i in sel if np.linalg.norm(P[d["fv"][i]].mean(0) - w) < 0.32]
used = np.unique(np.concatenate([d["fv"][i] for i in sel]))
mp = -np.ones(len(P), int)
mp[used] = np.arange(len(used))
F = [[int(mp[a]) for a in d["fv"][i]] for i in sel]
UV = [d["vt"][d["ft"][i]] for i in sel]
V = P[used]
A = np.load(W + "w0.npy")[used]  # MakeHuman weights (order of bones0 without watch)
# nail mask on base faces via the CC0 nail mask texture
nm = np.asarray(Image.open(MP + "textures/mpfb_fingernails.jpg").convert("L")) / 255.0
print("nailmask", nm.shape)
smp = lambda im, uv: im[
    np.clip(((1 - uv[..., 1]) * im.shape[0]).astype(int), 0, im.shape[0] - 1),
    np.clip((uv[..., 0] * im.shape[1]).astype(int), 0, im.shape[1] - 1),
]
nail = np.array([smp(nm, u.mean(0)) for u in UV])
print("nail faces", (nail > 0.5).sum(), nail.max())
# seams: uv discontinuities
es = {}
for fi, f in enumerate(F):
    m = len(f)
    for i in range(m):
        a, b = f[i], f[(i + 1) % m]
        ua, ub = UV[fi][i], UV[fi][(i + 1) % m]
        k = (min(a, b), max(a, b))
        es.setdefault(k, []).append((ua, ub) if a < b else (ub, ua))
seam = set(
    k
    for k, l in es.items()
    if len(l) == 2 and (np.abs(l[0][0] - l[1][0]).max() > 1e-5 or np.abs(l[0][1] - l[1][1]).max() > 1e-5)
)
print("seam edges", len(seam), "boundary", sum(len(l) == 1 for l in es.values()))
Q, FF, UU = V, F, UV
nv = len(V)
SM = None
fsrc = np.arange(len(F))
lev = []
for l in range(2):
    S, q, C = catmull(len(Q), FF)
    n0 = len(Q)
    # propagate seams
    E = []
    seen = {}
    for f in FF:
        f = list(f)
        for a, b in zip(f, f[1:] + f[:1]):
            k = (min(a, b), max(a, b))
            if k not in seen:
                seen[k] = len(seen)
    ns = set()
    for k in seam:
        e = n0 + seen[k]
        ns.add((min(k[0], e), max(k[0], e)))
        ns.add((min(k[1], e), max(k[1], e)))
    seam = ns
    UU = uv_catmull(UU, C)
    fsrc = fsrc[[c[0] for c in C]]
    Q = S @ Q
    FF = q
    SM = S if SM is None else S @ SM
    lev.append((n0, q.copy(), fsrc.copy()))
V2 = np.asarray(Q)
F2 = np.asarray(FF)
MHUV = UU
A2 = SM @ A
print(V2.shape, F2.shape)
me = bpy.data.meshes.new("h")
me.from_pydata((V2 * 20).tolist(), [], F2.tolist())
o = bpy.data.objects.new("h", me)
bpy.context.scene.collection.objects.link(o)
for e in me.edges:
    if (min(e.vertices), max(e.vertices)) in seam:
        e.use_seam = True
bpy.context.view_layer.objects.active = o
o.select_set(True)
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.uv.unwrap(method="ANGLE_BASED", margin=0.0)
bpy.ops.uv.minimize_stretch(iterations=60)
bpy.ops.object.mode_set(mode="OBJECT")
u = np.zeros(len(me.loops) * 2, "f4")
me.uv_layers[0].data.foreach_get("uv", u)
u = u.reshape(-1, 4, 2).astype(float)
# islands
import scipy.sparse as sp
from scipy.sparse.csgraph import connected_components

key = np.round(np.concatenate([F2.reshape(-1, 1), u.reshape(-1, 2) * 1e5], 1)).astype(np.int64)
_, ci = np.unique(key, axis=0, return_inverse=True)
ci = ci.reshape(-1, 4)
g = sp.coo_matrix((np.ones(3 * len(ci)), (np.repeat(ci[:, 0], 3), ci[:, 1:].ravel())), (ci.max() + 1,) * 2)
ni, lab = connected_components(g, False)
fl = lab[ci[:, 0]]
for i in range(ni):
    m = fl == i
    print(
        "island",
        i,
        m.sum(),
        u[m].reshape(-1, 2).min(0),
        u[m].reshape(-1, 2).max(0),
        ((V2[F2[m]].mean((0, 1)) - w) @ B * 1000).round(),
    )
print("joints local mm")
for n in names:
    if n.endswith("_l") and n[:-5] in ("index", "middle", "ring", "pinky", "thumb"):
        print(n, ((hd[n] - w) @ B * 1000).round(1), ((tl[n] - w) @ B * 1000).round(1))
print("elbow", ((el - w) @ B * 1000).round(1))
pickle.dump(
    dict(V=V2, F=F2, uv=u, mhuv=MHUV, isl=fl, A=A2, B=B, w=w, nail=nail[fsrc], lev=lev, nv0=nv),
    open(W + "hand_geo.pkl", "wb"),
)
