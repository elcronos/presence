from common import *

v, vt, fv, ft, fg = shaped()
G = groups(fv, fg)
body = G["body"]
lo, hi = v[body, 1].min(), v[body, 1].max()
print("raw height dm", hi - lo)
S = 1.78 / (hi - lo)
P = (v - [0, lo, 0]) * S * FLIP


# recentre fore-aft is left as authored (ankle under pelvis)
def volume():
    s = 0
    for f, g in zip(fv, fg):
        if g != "body":
            continue
        for i in range(1, len(f) - 1):
            s += np.dot(P[f[0]], np.cross(P[f[i]], P[f[i + 1]]))
    return s / 6


print("volume m3", volume(), "mass@985", volume() * 985)
J = lambda n: P[G[n]].mean(0)
rig = json.load(open(MP + "rigs/standard/rig.game_engine.json"))
order = []


def rec(n):
    order.append(n)
    kids = [k for k in rig if rig[k]["parent"] == n]
    pref = [
        "spine",
        "neck",
        "clavicle",
        "thigh",
        "head",
        "upperarm",
        "lowerarm",
        "hand",
        "thumb",
        "index",
        "middle",
        "ring",
        "pinky",
        "calf",
        "foot",
        "ball",
    ]
    for k in sorted(
        kids, key=lambda k: (k[-1] == "r", [i for i, p in enumerate(pref) if k.startswith(p)][0])
    ):
        rec(k)


rec("pelvis")
hd = {n: J(rig[n]["head"]["cube_name"]) for n in order}
tl = {n: J(rig[n]["tail"]["cube_name"]) for n in order}
unit = lambda a: a / np.linalg.norm(a)
# MakeHuman puts the finger roots at the web; the anatomical MCP heads sit about 17 mm further back, 10 mm under the
# dorsal skin. The thumb CMC is likewise too distal. Corrected here, weights are rebuilt to match in skinweights.py.
tris = np.array([[f[0], f[i], f[i + 1]] for f, g in zip(fv, fg) if g == "body" for i in range(1, len(f) - 1)])


def ray(o, d):
    a, b, c = P[tris[:, 0]], P[tris[:, 1]], P[tris[:, 2]]
    e1, e2 = b - a, c - a
    h = np.cross(d, e2)
    k = (e1 * h).sum(1)
    k[abs(k) < 1e-14] = 1e-14
    s_ = o - a
    u = (s_ * h).sum(1) / k
    q = np.cross(s_, e1)
    w_ = (q @ d) / k
    t = (e2 * q).sum(1) / k
    t = t[(u >= 0) & (w_ >= 0) & (u + w_ <= 1) & (t > 1e-6)]
    return t.min() if len(t) else np.nan


for s in "lr":
    w = hd[f"hand_{s}"]
    k = {f: hd[f"{f}_01_{s}"].copy() for f in ("index", "middle", "ring", "pinky")}
    D = np.cross(unit(k["middle"] - w), unit(k["pinky"] - k["index"]))
    D = unit(D if np.dot(hd[f"thumb_03_{s}"] - w, D) < 0 else -D)
    for f, back in (("index", 0.018), ("middle", 0.018), ("ring", 0.017), ("pinky", 0.015)):
        n = k[f] - back * unit(k[f] - w)
        t = ray(n, D)
        n2 = n + D * (t - 0.0105)
        print(f, s, "skin above joint", t)
        hd[f"{f}_01_{s}"] = n2
        d3 = hd[f"{f}_03_{s}"]
        d3 = d3 + 0.003 * unit(tl[f"{f}_03_{s}"] - d3)
        hd[f"{f}_03_{s}"] = d3
        tl[f"{f}_02_{s}"] = d3
    c = hd[f"thumb_01_{s}"]
    hd[f"thumb_01_{s}"] = c + 0.014 * unit(
        0.35 * (w - c) / np.linalg.norm(w - c) + 0.65 * unit(c - hd[f"thumb_02_{s}"])
    )
    tl[f"hand_{s}"] = hd[f"middle_01_{s}"].copy()


def frame(y, xh):
    y = unit(y)
    x = unit(xh - y * np.dot(xh, y))
    return np.stack([x, y, np.cross(x, y)], 1)


R = {}
for s in "lr":
    k = {f: hd[f"{f}_01_{s}"] for f in ("index", "middle", "ring", "pinky")}
    w = hd[f"hand_{s}"]
    across = unit(k["pinky"] - k["index"])
    fwd = unit(k["middle"] - w)
    dorsal = np.cross(fwd, across)
    # dorsal check: thumb lies on the palmar side of the metacarpal plane
    if np.dot(hd[f"thumb_03_{s}"] - w, dorsal) > 0:
        dorsal = -dorsal
    lat = unit(across - fwd * np.dot(across, fwd))
    R["_dorsal_" + s] = dorsal
    flex = np.cross(dorsal, fwd) * -1  # +rot about flex turns fwd toward palm
    if np.dot(np.cross(flex, fwd), -dorsal) < 0:
        flex = -flex
    R[f"hand_{s}"] = frame(tl[f"hand_{s}"] - w, flex)
    for f in ("index", "middle", "ring", "pinky"):
        a = [hd[f"{f}_0{i}_{s}"] for i in (1, 2, 3)] + [tl[f"{f}_03_{s}"]]
        n = np.cross(a[1] - a[0], a[3] - a[1])
        n = unit(n)
        if np.dot(n, flex) < 0:
            n = -n
        print(f, s, "flex plane vs hand flex axis deg", np.degrees(np.arccos(np.dot(n, flex))))
        ax = unit(0.35 * n + flex) if np.dot(n, flex) > 0.7 else flex
        for i in (1, 2, 3):
            R[f"{f}_0{i}_{s}"] = frame(tl[f"{f}_0{i}_{s}"] - hd[f"{f}_0{i}_{s}"], ax)
    a = [hd[f"thumb_0{i}_{s}"] for i in (1, 2, 3)] + [tl[f"thumb_03_{s}"]]
    n = unit(np.cross(a[2] - a[1], a[3] - a[2]))
    nn = unit(np.cross(a[1] - a[0], a[2] - a[1]))
    print("thumb", s, n, nn, flex, dorsal)
    for i in (1, 2, 3):
        R[f"thumb_0{i}_{s}"] = frame(tl[f"thumb_0{i}_{s}"] - hd[f"thumb_0{i}_{s}"], n)
    ua, la = tl[f"upperarm_{s}"] - hd[f"upperarm_{s}"], tl[f"lowerarm_{s}"] - hd[f"lowerarm_{s}"]
    e = unit(np.cross(ua, la))
    print("elbow angle", np.degrees(np.arccos(np.dot(unit(ua), unit(la)))), e)
    R[f"upperarm_{s}"] = frame(ua, e)
    R[f"lowerarm_{s}"] = frame(la, e)
    th, ca = tl[f"thigh_{s}"] - hd[f"thigh_{s}"], tl[f"calf_{s}"] - hd[f"calf_{s}"]
    # thigh: +X = hip flexion (knee moves to -Z); calf: +X = knee flexion (foot moves to +Z)
    R[f"thigh_{s}"] = frame(
        th, np.array([-1.0, 0, 0]) if np.cross([-1.0, 0, 0], th)[2] < 0 else np.array([1.0, 0, 0])
    )
    R[f"calf_{s}"] = frame(ca, -R[f"thigh_{s}"][:, 0])
    ft_ = tl[f"foot_{s}"] - hd[f"foot_{s}"]
    x = np.array([1.0, 0, 0])
    x = x if np.cross(x, ft_)[1] > 0 else -x
    R[f"foot_{s}"] = frame(ft_, x)
    R[f"ball_{s}"] = frame(tl[f"ball_{s}"] - hd[f"ball_{s}"], x)  # +X dorsiflexion
    cl = tl[f"clavicle_{s}"] - hd[f"clavicle_{s}"]
    R[f"clavicle_{s}"] = frame(cl, np.array([0, 0, -1.0]))
for n in order:
    if n.startswith(("pelvis", "spine", "neck", "head")):
        y = tl[n] - hd[n]
        x = np.array([1.0, 0, 0])
        if n == "pelvis" and y[1] < 0:
            print("pelvis bone points down", y)
        # forward flexion = +X
        if np.cross(x, unit(y))[2] > 0:
            x = -x
        R[n] = frame(y, x)
pickle.dump(
    dict(P=P, S=S, lo=lo, R=R, hd=hd, tl=tl, order=order, vt=vt, fv=fv, ft=ft, fg=fg),
    open(W + "stage0.pkl", "wb"),
)

# watch: +X toward the hand (3 o'clock, crown), +Y ulnar (12 o'clock), +Z out of the dial
w = hd["hand_l"]
ax = R["lowerarm_l"][:, 1]
D = R["_dorsal_l"]
Z = unit(D - ax * np.dot(D, ax))
c = w - ax * 0.040
import itertools

# skin contact plane from a small patch of rays so the case sits flat
o = c - 0 * Z
pts = []
Y = np.cross(Z, ax)
for a, b in itertools.product((-0.014, 0, 0.014), (-0.010, 0, 0.010)):
    q = o + ax * a + Y * b
    pts.append(q + Z * ray(q, Z))
pts = np.array(pts)
cc = pts.mean(0)
n = np.linalg.svd(pts - cc)[2][2]
n = n if n @ Z > 0 else -n
print("case tilt deg", np.degrees(np.arccos(n @ Z)))
X = unit(ax - n * (ax @ n))
Rw = np.stack([X, np.cross(n, X), n], 1)
if X @ ax < 0:
    raise SystemExit
pinky = hd["pinky_01_l"] - hd["index_01_l"]
print("12h toward ulnar", Rw[:, 1] @ pinky)
base = cc + n * max(((pts - cc) @ n).max() - 0.0008, 0)
watch = dict(
    caseback=base.tolist(), R=Rw.tolist(), dialHeight=0.0050, handHeights=dict(h=0.0056, m=0.0061, s=0.0066)
)
for k in "hms":
    b = "watch_" + k
    order.append(b)
    R[b] = Rw
    hd[b] = base + n * watch["handHeights"][k]
    tl[b] = hd[b] + Rw[:, 1] * 0.015
    rig[b] = dict(parent="lowerarm_l")
pickle.dump(
    dict(P=P, S=S, lo=lo, R=R, hd=hd, tl=tl, order=order, vt=vt, fv=fv, ft=ft, fg=fg, watch=watch),
    open(W + "stage0.pkl", "wb"),
)
for n in order:
    print(n, np.round(hd[n], 3), np.round(tl[n], 3))
bones = []
for n in order:
    M = np.eye(4)
    M[:3, :3] = R[n]
    M[:3, 3] = hd[n]
    p = rig[n]["parent"]
    bones.append(
        dict(
            name=n,
            parent=order.index(p) if p in order else -1,
            head=hd[n].round(6).tolist(),
            tail=tl[n].round(6).tolist(),
            bindWorld=M.T.ravel().round(8).tolist(),
        )
    )
assert all(b["parent"] < i for i, b in enumerate(bones)) and all(
    abs(np.linalg.det(np.array(b["bindWorld"]).reshape(4, 4)) - 1) < 1e-5 for b in bones
)
json.dump(bones, open(W + "bones0.json", "w"))
open(OUT + "bones.json", "w").write("[\n" + ",\n".join(json.dumps(b) for b in bones) + "\n]\n")
