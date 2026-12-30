"""Honest review: loads only the exported body.pbin + bones.json + textures, applies morphs and skinning like the engine, renders in Cycles."""

from skin import *
import rend as r, sys, struct
from scipy.optimize import least_squares

X, Y, Z = (1, 0, 0), (0, 1, 0), (0, 0, 1)


def load():
    b = open(OUT + "body.pbin", "rb").read()
    m, n = struct.unpack("<II", b[:8])
    j = json.loads(b[8 : 8 + n])
    o = (8 + n + 15) // 16 * 16
    S = {}
    for k, s in j["streams"].items():
        t = {"f32": "<f4", "u32": "<u4", "u8": "u1", "i16": "<i2"}[s["type"]]
        S[k] = np.frombuffer(b, t, s["count"] * s["n"], o + s["offset"]).reshape(-1, s["n"])
    return j["meta"], S


def octd(a):
    a = a / 32767.0
    z = 1 - np.abs(a).sum(1)
    n = np.concatenate([a, z[:, None]], 1)
    m = z < 0
    n[m, :2] = ((1 - np.abs(a[:, ::-1])) * np.where(a >= 0, 1, -1))[m]
    return n / np.linalg.norm(n, axis=1, keepdims=True)


ME, S = load()
BO = json.load(open(OUT + "bones.json"))
rg = Rig(BO)
wj = S["weights"] / 255.0


def deform(p):
    fl = lambda b: sum(d for a, d in p.get(b, []) if tuple(a) == X)
    c = lambda x: float(np.clip(x, 0, 1))
    w = dict(
        shape_elbow_l=c(fl("lowerarm_l") / 62),
        shape_elbow_r=c(fl("lowerarm_r") / 62),
        shape_seated=c((fl("thigh_l") + fl("thigh_r")) / 2 / 84),
    )
    P = S["pos"].astype(float)
    N = S["nrm"].astype(float)
    N0 = N.copy()
    for k, v in w.items():
        if v > 0:
            P = P + v * S[k]
            N = N + v * (octd(S[k + "_nrm"]) - N0)
    M, Wm = rg.pose(p)
    q, n = lbs(M, P, S["joints"], wj, N)
    return q, n, Wm


def solve(p, s, target, dorsal, fwd, x0=None, elbowdown=0.15):
    """arm angles so that the middle knuckle hits target with given back-of-hand and finger directions"""
    sg = 1 if s == "l" else -1
    u, l, h = f"upperarm_{s}", f"lowerarm_{s}", f"hand_{s}"

    def mk(a):
        q = dict(p)
        q[u] = [(X, a[0]), (Z, a[1]), (Y, a[2])]
        q[l] = [(X, a[3]), (Y, a[4])]
        q[h] = [(X, a[5]), (Z, a[6])]
        return q

    def f(a):
        _, Wm = rg.pose(mk(a))
        H = Wm[rg.i[h]]
        k = Wm[rg.i[f"middle_01_{s}"]][:3, 3]
        dd = -H[:3, 2]
        return np.r_[
            (k - target) * 30,
            (dd - dorsal) * 1.6,
            (H[:3, 1] - fwd) * 1.2,
            np.array(a) * [0.004, 0.004, 0.006, 0.002, 0.004, 0.012, 0.015],
            max(0, -a[3] - 30) * 0.1,
            max(0, a[3] - 95) * 0.1,
        ]

    best = min(
        (
            least_squares(f, x)
            for x in (
                [0] * 7,
                [30, 0, 0, 30, 40 * sg, 0, 0],
                [30, 20, 20, 30, -40 * sg, 0, 0],
                [-30, 0, 0, 40, 70 * sg, 0, 0],
            )
        ),
        key=lambda o: o.cost,
    )
    print("ik", s, best.cost.round(4), best.x.round(0))
    return mk(best.x)


def scene(
    p,
    camd,
    out,
    wh=(1100, 800),
    spp=14,
    fp=True,
    sun=(-0.55, 0.62, -0.75),
    hidehair=False,
    extra=None,
    sky=0.55,
    time_=(10, 9, 36),
    skipglass=False,
):
    p = dict(p)
    hh, mm, ss_ = time_
    p["watch_s"] = [(Z, -6 * ss_)]
    p["watch_m"] = [(Z, -6 * (mm + ss_ / 60))]
    p["watch_h"] = [(Z, -30 * (hh % 12 + mm / 60))]
    P, N, Wm = deform(p)
    r.reset(*wh, spp, sky=sky, sun=3.6, sundir=sun)
    T = ME["textures"]
    mats = {}

    def mt(part):
        k = part["textures"] + "/" + part["material"]
        if k in mats:
            return mats[k]
        t = T.get(part["textures"], {}) if part["material"] not in ("button", "thread", "thread_dark") else {}
        a = ME["materials"].get(part["material"], {})
        g = lambda n: OUT + t[n] if n in t else None
        rough = a.get("roughness", a.get("roughnessIfNoOrm", 0.6))
        skin = part["material"] == "skin"
        m = r.mat(
            k,
            a.get("baseColorLinear", (0.5, 0.5, 0.5)),
            rough,
            a.get("metallic", 0),
            g("albedo"),
            g("normal"),
            g("orm"),
            sss=1 if skin else 0,
            sssr=(0.003, 0.001, 0.0006),
            trans=1 if "glass" in k else 0,
            ior=1.12 if "glass" in k else 1.4,
            alpha=a.get("alphaMask", False),
        )
        mats[k] = m
        return m

    idx = S["idx"].ravel()
    arm = []
    for part in ME["parts"]:
        if fp and part["hideInFirstPerson"]:
            continue
        if skipglass and part["name"] == "watch_glass":
            continue
        f, c, v0, vn = part["firstIndex"], part["indexCount"], part["firstVertex"], part["vertexCount"]
        F = idx[f : f + c].reshape(-1, 3).astype(int) - v0
        sl = slice(v0, v0 + vn)
        o = r.mesh(P[sl], F, mt(part), S["uv"][sl], N[sl], name=part["name"])
        if part["name"].startswith(("hand_", "forearm_")):
            arm.append((part["name"][-1], o))
    bpy = r.bpy
    for s in "lr":  # one connected surface for the scatter
        ob = [o for q, o in arm if q == s]
        bpy.ops.object.select_all(action="DESELECT")
        [o.select_set(True) for o in ob]
        bpy.context.view_layer.objects.active = ob[0]
        bpy.ops.object.join()
    if extra:
        extra(P, Wm)
    r.cam(*camd)
    r.shoot(DOC + out if out[0] != "_" else W + out[1:])
    return P, Wm


SIT = {
    "thigh_l": [(X, 84)],
    "thigh_r": [(X, 84)],
    "calf_l": [(X, 84)],
    "calf_r": [(X, 84)],
    "spine_01": [(X, -2)],
    "spine_02": [(X, 4)],
    "head": [(X, 18)],
    "neck_01": [(X, 14)],
}
REL = {
    f"{f}_0{i}_{s}": [(X, a * k)]
    for s in "lr"
    for f, k in (("index", 0.8), ("middle", 1.0), ("ring", 1.1), ("pinky", 1.2))
    for i, a in ((1, -7), (2, 6), (3, 3))
}


def seated():
    p = dict(SIT, **REL)
    _, Wm = rg.pose(p)
    for s, sg in (("l", -1), ("r", 1)):
        a, b = Wm[rg.i["thigh_" + s]][:3, 3], Wm[rg.i["calf_" + s]][:3, 3]
        t = a + (b - a) * 0.60 + np.array([sg * 0.005, 0.128, 0])
        f = np.array([-sg * 0.22, 0.03, -1.0])
        f /= np.linalg.norm(f)
        dn = np.array([sg * 0.14, 0.98, -0.03])
        p = solve(p, s, t, dn / np.linalg.norm(dn), f)
    return p


def eye(p, back=0):
    _, Wm = rg.pose(p)
    H = Wm[rg.i["head"]]
    B = rg.B[rg.i["head"]]
    return (H @ np.linalg.inv(B) @ np.r_[0, 1.675, -0.125, 1])[:3]


def floor(P, Wm):
    y = P[:, 1].min()
    q = np.array([[-2, y, -3], [2, y, -3], [2, y, 1.5], [-2, y, 1.5]])
    r.mesh(q, [[0, 3, 2, 1]], r.mat("fl", (0.52, 0.47, 0.38), 0.6))


def watchpose():
    p = dict(SIT, **REL)
    e = eye(p)
    t = e + np.array([0.05, -0.27, -0.27])
    f = np.array([0.93, 0.12, -0.15])
    f /= np.linalg.norm(f)
    view = e - t
    d = view / np.linalg.norm(view)
    d = d - f * (d @ f)
    d /= np.linalg.norm(d)
    return solve(p, "l", t + f * 0.05, d, f)


def grip(s="r", cur=(48, 62, 38)):
    p = dict(SIT)
    e = np.array([0.16, 1.18, -0.52])
    p.update(
        {
            f"{f}_0{i}_{s}": [(X, a * k)]
            for f, k in (("index", 0.92), ("middle", 1.0), ("ring", 1.04), ("pinky", 1.06))
            for i, a in zip((1, 2, 3), cur)
        }
    )
    p.update({f"thumb_01_{s}": [(X, 12), (Z, 0)], f"thumb_02_{s}": [(X, 22)], f"thumb_03_{s}": [(X, 30)]})
    sg = 1 if s == "r" else -1
    f = np.array([-0.15 * sg, 0.12, -1.0])
    f /= np.linalg.norm(f)
    return solve(p, s, e, np.array([0.95 * sg, 0.3, 0.0]) / np.hypot(0.95, 0.3), f)


def bar(s, rad=0.011):
    def f(P, Wm):
        floor(P, Wm)
        q = np.array(
            [
                Wm[rg.i[f"{x}_02_{s}"]][:3, 3] * 0.5 + Wm[rg.i[f"{x}_03_{s}"]][:3, 3] * 0.5
                for x in ("index", "middle", "ring", "pinky")
            ]
        )
        k = np.array(
            [
                Wm[rg.i[f"{x}_01_{s}"]][:3, 3] * 0.55 + Wm[rg.i[f"{x}_02_{s}"]][:3, 3] * 0.45
                for x in ("index", "middle", "ring", "pinky")
            ]
        )
        H = Wm[rg.i["hand_" + s]]
        pal = H[:3, 2]
        c = k.mean(0) + pal * (0.0105 + rad)
        ax = k[0] - k[3]
        ax /= np.linalg.norm(ax)
        a = np.linspace(0, 2 * np.pi, 33)[:-1]
        u = np.cross(ax, [0, 0, 1.0])
        u /= np.linalg.norm(u)
        v = np.cross(ax, u)
        V = np.concatenate(
            [c + ax * h + rad * (np.outer(np.cos(a), u) + np.outer(np.sin(a), v)) for h in (-0.15, 0.15)]
        )
        r.mesh(
            V,
            [[i, (i + 1) % 32, 32 + (i + 1) % 32, 32 + i] for i in range(32)],
            r.mat("bar", (0.12, 0.12, 0.13), 0.3, 1),
        )

    return f


if __name__ == "__main__":
    for v in sys.argv[1:]:
        if v == "lap":
            p = seated()
            e = eye(p)
            scene(p, (e, e + np.array([0, -0.85, -0.40]), 75), "01_seated_lap.jpg", extra=floor)
        if v == "hand":
            p = seated()
            _, Wm = rg.pose(p)
            k = Wm[rg.i["middle_01_l"]][:3, 3]
            scene(
                p,
                (k + np.array([0.07, 0.27, -0.02]), k + np.array([0.0, 0, -0.02]), 36, (0.0, 0, -1)),
                "02_hand_on_thigh.jpg",
                extra=floor,
            )
        if v == "watch":
            p = watchpose()
            e = eye(p)
            c = rg.pose(p)[1][rg.i["watch_h"]][:3, 3]
            scene(p, (e, c, 40), "03_reading_watch.jpg")
        if v == "watchc":
            p = watchpose()
            e = eye(p)
            c = rg.pose(p)[1][rg.i["watch_h"]][:3, 3]
            scene(p, (c + (e - c) * 0.5, c, 22), "04_watch_close.jpg")
        if v == "grip":
            p = grip()
            k = rg.pose(p)[1][rg.i["middle_01_r"]][:3, 3]
            scene(p, (k + np.array([-0.05, 0.12, 0.30]), k, 38), "05_grip_bar.jpg", extra=bar("r"))
        if v == "grip2":
            p = grip()
            k = rg.pose(p)[1][rg.i["middle_01_r"]][:3, 3]
            scene(p, (k + np.array([-0.30, 0.06, -0.02]), k, 38), "06_grip_bar_inside.jpg", extra=bar("r"))
        if v == "stand":
            scene(
                {},
                ((-0.95, 1.45, -2.6), (0, 0.88, 0), 42),
                "07_standing.jpg",
                (800, 1100),
                20,
                False,
                extra=floor,
            )
        if v == "sit3":
            p = seated()
            scene(
                p,
                ((-1.0, 1.5, -2.0), (0, 0.85, -0.15), 42),
                "08_seated_third.jpg",
                (900, 1000),
                20,
                False,
                extra=floor,
            )
        if v == "thumb":
            p = {"thumb_02_l": [(X, 8)]}
            _, Wm = rg.pose(p)
            H = Wm[rg.i["thumb_03_l"]]
            k = H[:3, 3] + H[:3, 1] * 0.014
            scene(
                p,
                (k - H[:3, 2] * 0.13 + H[:3, 0] * 0.05, k, 24),
                "_thumb.jpg",
                (900, 700),
                12,
                sun=tuple(-H[:3, 2] + [0.3, 0.5, 0]),
            )
        if v == "back":
            scene({}, ((0.9, 1.45, 2.6), (0, 0.88, 0), 42), "_back.jpg", (700, 900), 12, False)
