"""Collect every part, build corrective morphs, write web/assets/body.pbin"""

from cloth import *
from bake import weld, vtan
from skin import Rig
import re, struct

ss = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))
from subd import catmull, uv_catmull

bones = json.load(open(OUT + "bones.json"))
bn = [b["name"] for b in bones]
bi = {n: i for i, n in enumerate(bn)}
NB = len(bn)
d = pickle.load(open(W + "stage0.pkl", "rb"))
hd = d["hd"]
P0 = d["P"]
A0 = np.zeros((len(P0), NB))
q = np.load(W + "w0.npy")
A0[:, : q.shape[1]] = q
mir = np.array(
    [bi[n[:-1] + ("r" if n[-1] == "l" else "l")] if n[-2:] in ("_l", "_r") else i for i, n in enumerate(bn)]
)
PARTS = []


def add(name, mat, P, T, uv, Wt, N=None, morph=None, tex=None):
    P = np.asarray(P, float)
    T = np.asarray(T, int)
    u, inv = np.unique(T, return_inverse=True)
    if N is None:
        N = vnormals(P, T)
    PARTS.append(
        dict(
            name=name,
            mat=mat,
            P=P[u],
            T=inv.reshape(-1, 3),
            uv=np.asarray(uv)[u],
            W=Wt[u],
            N=N[u],
            morph={k: (a[u], b[u]) for k, (a, b) in (morph or {}).items()},
            tex=tex or mat,
        )
    )


def smoothN(P, T):
    _, i, inv = np.unique(np.round(P * 1e6).astype(np.int64), axis=0, return_index=True, return_inverse=True)
    inv = inv.ravel()
    return vnormals(P[i], inv[T])[inv]


rigid = lambda n, b: np.tile(np.eye(NB)[bi[b]], (n, 1))
# ---------------- hands and forearms
h = pickle.load(open(W + "hand_mesh.pkl", "rb"))
V = h["V"]
N = vnormals(V, tri(h["F"]))
e = hd["lowerarm_l"]
w = hd["hand_l"]
ax = (w - e) / np.linalg.norm(w - e)
vs = h["vsrc"]
keep = ((V[h["F"]].mean(1) - e) @ ax) > 0.012
Fh, Fa = h["Fw"][h["hand"]], h["Fw"][~h["hand"] & keep]
Pv, Nv, Wv, uv = V[vs], N[vs], h["Wt"][vs], h["uvw"]
M = np.array([-1, 1, 1.0])
for s in "lr":
    p, n, wt, fl = (Pv, Nv, Wv, 1) if s == "l" else (Pv * M, Nv * M, Wv[:, mir], -1)
    add("hand_" + s, "skin", p, tri(Fh)[:, ::fl], uv, wt, n, tex="hand")
    add("forearm_" + s, "skin", p, tri(Fa)[:, ::fl], uv, wt, n, tex="arm")
    for k, f in enumerate(("thumb", "index", "middle", "ring", "pinky")):
        nl = h["nails"][k]
        pn = nl["P"] if s == "l" else nl["P"] * M
        add(
            "nails_" + s,
            "nail",
            pn,
            tri(nl["F"])[:, ::fl],
            nl["uv"],
            rigid(len(pn), f"{f}_03_{s}"),
            tex="hand",
        )
# ---------------- fine forearm hair (opaque tapered blades, 3 triangles each)
rng = np.random.default_rng(7)
Ta = np.concatenate([tri(Fa), tri(Fh)])
c = Pv[Ta].mean(1)
nn = Nv[Ta].mean(1)
loc = (c - w) @ h["B"] * 1000
dors = nn @ h["B"][:, 2]
rad_ = nn @ h["B"][:, 0]
wc = np.array(d["watch"]["caseback"])
s_ = (c - w) @ ax * 1000
dens = (
    ss(-0.35, 0.35, dors + 0.35 * rad_)
    * np.where(loc[:, 1] < 0, 1, 0.30 * (1 - ss(35, 60, loc[:, 1])) * ss(-0.2, 0.5, dors))
    * (np.abs(s_ + 40) > 13)
    * (1 - 0.0)
)
ar = np.linalg.norm(np.cross(Pv[Ta[:, 1]] - Pv[Ta[:, 0]], Pv[Ta[:, 2]] - Pv[Ta[:, 0]]), axis=1) * dens
pr = ar / ar.sum()
n = 1250
f = rng.choice(len(Ta), n, p=pr)
b = rng.dirichlet((1, 1, 1), n)
T_ = Ta[f]
R0 = (Pv[T_] * b[..., None]).sum(1)
Nn = (Nv[T_] * b[..., None]).sum(1)
Wn = (Wv[T_] * b[..., None]).sum(1)
lat = np.cross(Nn, ax)
sw = 0.55 * native.perlin(R0, 22.0, 3)[:, None] + rng.normal(0, 0.22, (n, 1))
g = ax * 0.9 - lat * (0.45 + sw) * np.sign(1)
g = g - Nn * (g * Nn).sum(1)[:, None]
g /= np.linalg.norm(g, axis=1)[:, None]
L_ = rng.uniform(0.005, 0.0125, n)[:, None]
sd = np.cross(Nn, g)
wd = 0.000035
P_ = np.stack(
    [
        R0 - sd * wd - Nn * 0.0003,
        R0 + sd * wd - Nn * 0.0003,
        R0 + g * L_ * 0.5 + Nn * L_ * 0.26 - sd * wd * 0.8,
        R0 + g * L_ * 0.5 + Nn * L_ * 0.26 + sd * wd * 0.8,
        R0 + g * L_ + Nn * L_ * 0.24,
    ],
    1,
).reshape(-1, 3)
k = np.arange(n)[:, None] * 5
Th = np.concatenate([k + [0, 1, 3], k + [0, 3, 2], k + [2, 3, 4]])
uvh = np.tile([[0, 0], [1, 0], [0, 0.5], [1, 0.5], [0.5, 1]], (n, 1)).astype(float)
Wh = np.repeat(Wn, 5, 0)
Nh = np.repeat(Nn, 5, 0)
add("armhair_l", "hair_fine", P_, Th, uvh, Wh, Nh)
add("armhair_r", "hair_fine", P_ * M, Th[:, ::-1], uvh, Wh[:, mir], Nh * M)
# ---------------- feet, neck/chest, head: one Catmull-Clark level of the base mesh, original uv layout
F = [f for f, g in zip(d["fv"], d["fg"]) if g == "body"]
UV = [d["vt"][t] for t, g in zip(d["ft"], d["fg"]) if g == "body"]
S, Q, C = catmull(len(P0), F)
P1 = np.asarray(S @ P0)
A1 = np.asarray(S @ A0)
u1 = uv_catmull(UV, C)
N1 = vnormals(P1, tri(Q))
vs1, uv1, Q1 = weld(Q, u1)
c = P1[Q].mean(1)
armw = (
    A1[
        :,
        [
            i
            for i, b in enumerate(bn)
            if b.startswith(("upperarm", "lowerarm", "hand", "index", "mid", "ring", "pink", "thumb"))
        ],
    ]
    .sum(1)[Q]
    .mean(1)
)


def reg(name, mask, mat="skin", tex="body"):
    add(name, mat, P1[vs1], tri(Q1[mask]), uv1, A1[vs1], N1[vs1], tex=tex)


reg("foot_l", (c[:, 1] < 0.30) & (c[:, 0] < 0))
reg("foot_r", (c[:, 1] < 0.30) & (c[:, 0] > 0))
hy = lambda z: 1.515 + 0.25 * z
reg("neck", (c[:, 1] > 1.20) & (c[:, 1] <= hy(c[:, 2])) & (np.abs(c[:, 0]) < 0.14) & (armw < 0.3))
Q0 = np.array([f if len(f) == 4 else f + [f[-1]] for f in F])
u0 = np.array([u if len(u) == 4 else np.r_[u, u[-1:]] for u in UV])
vs0, uv0, Qw = weld(Q0, u0)
c0 = P0[Q0].mean(1)
T0 = tri(Qw[c0[:, 1] > hy(c0[:, 2]) - 0.008])
T0 = T0[(T0[:, 0] != T0[:, 1]) & (T0[:, 1] != T0[:, 2]) & (T0[:, 2] != T0[:, 0])]
add("head", "skin", P0[vs0], T0, uv0, A0[vs0], smoothN(P0[vs0], T0), tex="body")
G = {}
for f, g in zip(d["fv"], d["fg"]):
    G.setdefault(g, []).append(f)
for s, g in (("l", "helper-l-eye"), ("r", "helper-r-eye")):
    f = G[g]
    u = np.unique(np.concatenate(f))
    mp = {a: i for i, a in enumerate(u)}
    p = P0[u]
    ce = (p.min(0) + p.max(0)) / 2
    r_ = (p[:, 0].max() - p[:, 0].min()) / 2
    q = (p - ce) / r_
    T = np.array([[mp[x[0]], mp[x[i]], mp[x[i + 1]]] for x in f for i in range(1, len(x) - 1)])
    a = np.arccos(np.clip(-q[:, 2], -1, 1)) / np.pi
    t = np.arctan2(q[:, 1], q[:, 0])
    add(
        "eyes",
        "eye",
        p,
        T,
        np.stack([0.5 + a * 0.5 * np.cos(t), 0.5 + a * 0.5 * np.sin(t)], 1),
        rigid(len(p), "head"),
    )


def mhclo(folder, name):
    v, vt, fv, ft, _ = load_obj(f"{MH}{folder}/{name}/{name}.obj")
    sc = {}
    rows = []
    on = False
    for l in open(f"{MH}{folder}/{name}/{name}.mhclo"):
        s = l.split()
        if not s:
            continue
        if s[0] in ("x_scale", "y_scale", "z_scale"):
            sc[s[0][0]] = (int(s[1]), int(s[2]), float(s[3]))
        elif s[0] == "verts":
            on = True
        elif on:
            try:
                rows.append([float(x) for x in s])
            except ValueError:
                on = False
    raw = P0 * FLIP
    k = np.array([abs(raw[sc[a][0]][i] - raw[sc[a][1]][i]) / sc[a][2] for i, a in enumerate("xyz")])
    P = (
        np.array(
            [
                (
                    raw[int(r[0])]
                    if len(r) == 1
                    else r[3] * raw[int(r[0])]
                    + r[4] * raw[int(r[1])]
                    + r[5] * raw[int(r[2])]
                    + np.array(r[6:9]) * k
                )
                for r in rows
            ]
        )
        * FLIP
    )
    m = len(fv[0])
    Fq = np.array([f if len(f) == 4 else f + [f[-1]] for f in fv])
    uq = np.array([vt[t if len(t) == 4 else t + [t[-1]]] for t in ft])
    vs, uu, Fn = weld(Fq, uq)
    T = tri(Fn)
    T = T[(T[:, 0] != T[:, 1]) & (T[:, 1] != T[:, 2]) & (T[:, 2] != T[:, 0])]
    return P[vs], T, uu


for fo, na, pn in (("hair", "short02", "hair"), ("eyebrows", "eyebrow001", "brows")):
    p, t, u = mhclo(fo, na)
    add(pn, "hair" if pn == "hair" else "hair_brow", p, t, u, rigid(len(p), "head"), smoothN(p, t))
    print(pn, len(t), p.mean(0).round(3))
# ---------------- garments with corrective morphs
gm = pickle.load(open(W + "garments.pkl", "rb"))


def unapply(Mx, Wt, Vv):
    q = np.einsum("vk,kij->vij", Wt, Mx)
    A = q[:, :3, :3]
    U, sg, Vt = np.linalg.svd(A)
    sg = np.maximum(sg, 0.35)
    Ai = np.einsum("vji,vj,vkj->vik", Vt, 1 / sg, U)
    return np.einsum("vij,vj->vi", Ai, Vv - q[:, :3, 3])


def top4(w):
    j = np.argsort(-w, 1)[:, :4]
    o = np.zeros_like(w)
    np.put_along_axis(o, j, np.take_along_axis(w, j, 1), 1)
    return o / o.sum(1, keepdims=True)


for gname, g in gm.items():
    for p in g["parts"]:
        Wt = top4(p["W"])
        B = p["P"]["bind"]
        T = p["T"]
        Nb = smoothN(B, T)
        mo = {}
        if "elb" in p["P"]:
            full = unapply(g["M"]["elb"], Wt, p["P"]["elb"]) - B
            for s in "lr":
                k = Wt[:, [bi["upperarm_" + s], bi["lowerarm_" + s]]].sum(1)
                D = full * ss(0.15, 0.75, k)[:, None]
                mo["shape_elbow_" + s] = (D, smoothN(B + D, T))
        if "seat" in p["P"]:
            full = unapply(g["M"]["seat"], Wt, p["P"]["seat"]) - B
            k = (1 - ss(1.12, 1.32, B[:, 1])) if gname == "shirt" else np.ones(len(B))
            k = k * (
                1
                - ss(0.1, 0.4, Wt[:, [bi[f"{a}_{s}"] for a in ("upperarm", "lowerarm") for s in "lr"]].sum(1))
            )
            D = full * k[:, None]
            l = np.linalg.norm(D, axis=1)
            D *= np.minimum(1, 0.26 / np.maximum(l, 1e-9))[:, None]
            mo["shape_seated"] = (D, smoothN(B + D, T))
        nm = {
            "button": gname + "_buttons",
            "thread": gname + "_thread",
            "thread_dark": gname + "_thread",
        }.get(p["name"], gname)
        add(
            nm,
            p["name"] if p["name"] in ("button", "thread", "thread_dark") else gname,
            B,
            T,
            p["uv"],
            Wt,
            Nb,
            mo,
        )
# ---------------- watch
wa = pickle.load(open(W + "watch.pkl", "rb"))
for k, o in wa["parts"].items():
    b = {"watch_hand_h": "watch_h", "watch_hand_m": "watch_m", "watch_hand_s": "watch_s"}.get(k, "lowerarm_l")
    add(k, k, o["P"] / 1000 @ wa["R"].T + wa["c"], o["T"], o["U"], rigid(len(o["P"]), b), o["N"] @ wa["R"].T)
# ---------------- write
order = []
[order.append(p["name"]) for p in PARTS if p["name"] not in order]
PARTS.sort(key=lambda p: order.index(p["name"]))
off = 0
cnt = 0
meta = []
X = {k: [] for k in ("pos", "nrm", "tan", "uv", "joints", "weights", "idx")}
MS = ("shape_elbow_l", "shape_elbow_r", "shape_seated")
DM = {m: [] for m in MS}
NM = {m: [] for m in MS}


def octa(n):
    n = n / np.abs(n).sum(1, keepdims=True)
    o = n[:, :2].copy()
    m = n[:, 2] < 0
    sg = np.where(n[:, :2] >= 0, 1, -1)
    o[m] = ((1 - np.abs(n[:, 1::-1])) * sg)[m]
    return np.round(np.clip(o, -1, 1) * 32767).astype("<i2")


for p in PARTS:
    n = len(p["P"])
    w4 = np.argsort(-p["W"], 1)[:, :4]
    ww = np.take_along_axis(p["W"], w4, 1)
    ww /= ww.sum(1, keepdims=True)
    q = np.floor(ww * 255).astype(int)
    q[:, 0] += 255 - q.sum(1)
    w4[q == 0] = 0
    X["pos"].append(p["P"].astype("<f4"))
    X["nrm"].append(p["N"].astype("<f4"))
    X["tan"].append(vtan(p["P"], p["T"], p["uv"], p["N"]).astype("<f4"))
    X["uv"].append(p["uv"].astype("<f4"))
    X["joints"].append(w4.astype("u1"))
    X["weights"].append(q.astype("u1"))
    X["idx"].append((p["T"] + off).astype("<u4").ravel())
    for m in MS:
        D, Nn = p["morph"].get(m, (np.zeros((n, 3)), p["N"]))
        DM[m].append(D.astype("<f4"))
        NM[m].append(octa(Nn))
    ic = p["T"].size
    if meta and meta[-1]["name"] == p["name"]:
        meta[-1]["indexCount"] += ic
        meta[-1]["vertexCount"] += n
    else:
        meta.append(
            dict(
                name=p["name"],
                material=p["mat"],
                textures=p["tex"],
                firstIndex=cnt,
                indexCount=ic,
                firstVertex=off,
                vertexCount=n,
            )
        )
    off += n
    cnt += ic
for m in meta:
    m["hideInFirstPerson"] = m["name"] in ("head", "hair", "brows", "eyes")
R = wa["R"]
wt = d["watch"]
TX = lambda a: {
    "albedo": f"body_{a}_albedo.jpg",
    "normal": f"body_{a}_normal.jpg",
    "orm": f"body_{a}_orm.jpg",
}
MAT = json.load(open(os.path.dirname(os.path.abspath(__file__)) + "/materials.json"))
js = dict(
    meta=dict(
        parts=meta,
        frame="runtime: metres, +Y up, facing -Z, character left = -X; uv origin bottom-left (v up): sample images with v flipped, i.e. v_image = 1 - v",
        uvOrigin="bottom-left",
        tangent="bitangent = cross(nrm,tan.xyz)*tan.w, OpenGL (+Y) normal maps",
        textures=MAT["textures"],
        materials=MAT["materials"],
        boneAxes="local +Y head to tail, local +X flexion axis (positive rotation flexes); see pipeline/body/BONES.md",
        watch=dict(
            center=(wa["c"] + R[:, 2] * wt["dialHeight"]).tolist(),
            normal=R[:, 2].tolist(),
            twelve=R[:, 1].tolist(),
            three=R[:, 0].tolist(),
            parentBone="lowerarm_l",
            bones=["watch_h", "watch_m", "watch_s"],
            bindTime="all hands at 12",
            rotation="rotate each hand bone about its local +Z by -angle (clockwise): hours 30 deg/h, minutes 6 deg/min, seconds 6 deg/s",
        ),
        morphs=dict(
            note="position = pos + sum(w*delta), before skinning. normal = normalize(nrm + sum(w*(oct_decode(shape_X_nrm)-nrm))).",
            normalEncoding="shape_*_nrm: i16x2 snorm octahedral",
            shape_elbow_l="w = clamp(flexion of lowerarm_l beyond bind pose / 62 deg, 0, 1), flexion = local +X rotation",
            shape_elbow_r="same for lowerarm_r",
            shape_seated="w = clamp(mean flexion of thigh_l and thigh_r beyond bind pose / 84 deg, 0, 1)",
        ),
    ),
    streams={},
)
ST = {k: np.concatenate(v) for k, v in X.items()}
ST["idx"] = ST["idx"].reshape(-1, 1)
for m in MS:
    ST[m] = np.concatenate(DM[m])
    ST[m + "_nrm"] = np.concatenate(NM[m])
ty = {"f": "f32", "u4": "u32", "u1": "u8", "i2": "i16"}
pos = 0
blob = []
for k, a in ST.items():
    pos += (-pos) % 16
    js["streams"][k] = dict(
        type={"<f4": "f32", "<u4": "u32", "|u1": "u8", "<i2": "i16"}[a.dtype.str],
        n=a.shape[1],
        count=len(a),
        offset=pos,
    )
    blob.append((pos, a.tobytes()))
    pos += a.nbytes
j = json.dumps(js).encode()
hdr = struct.pack("<II", 0x4E494250, len(j)) + j
hdr += b"\0" * ((-len(hdr)) % 16)
buf = bytearray(pos)
for o_, b in blob:
    buf[o_ : o_ + len(b)] = b
open(OUT + "body.pbin", "wb").write(hdr + buf)
print("verts", off, "tris", cnt // 3, "MB", (len(hdr) + pos) / 1e6)
for m in meta:
    print(m["name"], m["material"], m["indexCount"] // 3)
assert np.isfinite(ST["pos"]).all() and np.isfinite(ST["tan"]).all() and np.isfinite(ST["shape_seated"]).all()
