from hand_field import *
from bake import *
from subd import *
import sys

h = pickle.load(open(W + "hand_mesh.pkl", "rb"))
V, F, B, w = h["V"], h["F"], h["B"], h["w"]
J = setup()
isl = h["isl"]
u = h["uv"].copy()
hand, uvv, vsrc, Fw = h["hand"], h["uvw"], h["vsrc"], h["Fw"]
# renderable level mix: hand at level 2; forearm level 1 is handled at export
T0 = tri(F)
N = vnormals(V, T0)
Pv = V[vsrc]
Nv = N[vsrc]
TT = tri(Fw)
Tn = vtan(Pv, TT, uvv, Nv)
isT = np.r_[hand, hand]
q0 = ((h["V0"] - w) @ B * 1000)[vsrc]
n0 = h["n0"][vsrc]
sh = h["share"][vsrc]
low = h["low"][vsrc]
mu = np.concatenate([h["mhuv"][:, [0, 1, 2]], h["mhuv"][:, [0, 2, 3]]])
Tu, Tv = tangents(Pv, TT, uvv[TT], Nv)
sk = (
    np.asarray(
        Image.open(MH + "skins/young_caucasian_male2/young_lightskinned_male_diffuse2.png").convert("RGB")
    ).astype("f4")
    / 255
)
sk = lin(sk)
sk = np.stack([ndi.gaussian_filter(sk[..., k], 3.5) for k in range(3)], -1)
L_ = lambda *c: lin(np.array(c) / 255.0)
from nails import ncell


def nail_paint(im, mode):
    R = im.shape[0]
    for k in range(5):
        x0, y0, cw, ch = ncell(k)
        X0, X1 = int(x0 * R), min(int((x0 + cw) * R), R)
        Y0, Y1 = int((1 - y0 - ch) * R), int((1 - y0) * R)
        X, Y = np.meshgrid(np.arange(X0, X1) + 0.5, np.arange(Y0, Y1) + 0.5)
        s = ((X / R - x0) / cw - 0.06) / 0.88 * 2 - 1
        t = ((1 - Y / R - y0) / ch - 0.06) / 0.88
        p = np.stack([s.ravel() * 5, t.ravel() * 11, np.full(s.size, k * 9.0)], 1).astype("f4")
        sh_ = s.shape
        ln = perlin(p * np.array([3.2, 0.10, 1], "f4"), 1.0, 5, 3).reshape(sh_)
        mo = perlin(p, 0.35, 6, 2).reshape(sh_)
        fi = perlin(p, 3.0, 7).reshape(sh_)
        edge = 0.962 - 0.045 * s * s + 0.006 * mo
        free = ss(-0.012, 0.012, t - edge)
        lun = 1 - ss(-0.035, 0.05, t - (0.20 + 0.02 * mo - 0.13 * s * s) * (1.0 if k < 3 else 0.7))
        base = 1 - ss(0.0, 0.07, t + 0.02 * mo)
        if mode == 0:
            c = L_(209, 156, 136) * np.ones(sh_ + (3,))
            c = c * (1 + mo[..., None] * np.array([0.03, 0.07, 0.06]) + 0.02 * ln[..., None])
            on = (ss(0.72, 0.9, t) * (1 - free))[..., None]
            c = c * (1 - on * np.array([0.03, 0.14, 0.13]))
            c = c * (1 - lun[..., None] * 0.55) + L_(218, 178, 160) * lun[..., None] * 0.55
            c = c * (1 - free[..., None]) + L_(206, 184, 162) * free[..., None]
            pb = np.exp(-(((t - edge + 0.016) / 0.012) ** 2))[..., None] * 0.35
            c = c * (1 - pb * np.array([0.05, 0.25, 0.22]))
            sd = ss(0.82, 1.0, np.abs(s))[..., None]
            c = c * (1 - sd * np.array([0.08, 0.2, 0.2]))
            c = c * (1 - base[..., None] * np.array([0.1, 0.2, 0.2]))
            im[Y0:Y1, X0:X1] = srgb(c)
        elif mode == 1:
            h = ln * 0.012 + fi * 0.002
            gx = np.gradient(h, axis=1) * R * 2.2 * 0.012
            gy = -np.gradient(h, axis=0) * R * 2.2 * 0.012
            n = np.stack([-gx * 0.25, -gy * 0.25, np.ones(sh_)], -1)
            n /= np.linalg.norm(n, axis=-1, keepdims=True)
            im[Y0:Y1, X0:X1] = n * 0.5 + 0.5
        else:
            im[Y0:Y1, X0:X1] = np.stack(
                [
                    1 - 0.25 * base,
                    np.clip(0.33 + 0.05 * mo + 0.05 * np.abs(ln) + 0.15 * free + 0.12 * base, 0, 1),
                    0.5 * np.ones(sh_) - 0.4 * free,
                ],
                -1,
            )


for name, sel, res in (("hand", isT, 4096), ("arm", ~isT, 2048)):
    if len(sys.argv) > 1 and sys.argv[1] != name:
        continue
    ti = np.where(sel)[0]
    t = TT[ti]
    uvT = uvv[t]
    im, m = bake(uvT, [q0[t], n0[t], sh[t], low[t][..., None], mu[ti]], res)
    mask = m >= 0
    X = im[mask]
    del im
    f = field(
        X[:, :3], X[:, 3:6] / np.linalg.norm(X[:, 3:6], axis=1, keepdims=True), np.clip(X[:, 6:11], 0, 1), J
    )
    n1, n2, n3 = f["nz"]
    H = np.zeros((res, res), "f4")
    hh = f["hi"]
    H[mask] = hh
    im2, _ = bake(uvT, [Nv[t], Tn[t]], res)
    nn = normal_from_height(
        H, mask, m, Tu[ti].astype("f4"), Tv[ti].astype("f4"), im2[mask][:, :3], im2[mask][:, 3:], res
    )
    del im2
    im = np.zeros((res, res, 3), "f4")
    im[mask] = nn * 0.5 + 0.5
    im = pad(im, mask)
    if name == "hand":
        nail_paint(im, 1)
    save(im, f"body_{name}_normal.jpg", 90)
    # ---- albedo (linear)
    q = X[:, :3]
    pal = f["palm"][:, None]
    tanned = ss(-60, 120, -q[:, 1])[:, None]
    c = (1 - pal) * L_(193, 150, 122) + pal * L_(
        201, 154, 127
    )  # the palm is only a little lighter than the tanned back
    uvp = X[:, 12:14]
    base = np.stack(
        [
            ndi.map_coordinates(sk[..., k], [(1 - uvp[:, 1]) * 2048 - 0.5, uvp[:, 0] * 2048 - 0.5], order=1)
            for k in range(3)
        ],
        1,
    )
    ref = np.median(base[f["palm"] > 0.7], 0) * pal + np.median(base[f["palm"] < 0.3], 0) * (1 - pal)
    rat = np.clip(base / ref, 0.6, 1.5)
    wt = ((0.18 if name == "hand" else 0.0) * ss(12, 35, q[:, 1]))[:, None]
    c = c * rat**wt
    red = f["red"][:, None] * np.clip(0.8 + 0.5 * n1, 0.3, 1.3)[:, None]
    c = c * (1 - red * np.array([0.05, 0.17, 0.15]))
    # blood showing through the palm: finger pulps, thenar, hypothenar and the pads under the fingers, broken into blotches
    g2 = lambda x0, y0, sx, sy: np.exp(-(((q[:, 0] - x0) / sx) ** 2) - ((q[:, 1] - y0) / sy) ** 2)
    bd_ = np.clip(1 - X[:, 6:11].sum(1), 0, 1)
    pu = np.clip((f["red"] - 0.05) / 0.5, 0, 1) * np.clip(X[:, 6:11].sum(1), 0, 1)
    flush = (
        np.maximum.reduce([0.85 * g2(24, 34, 13, 20), 0.8 * g2(-25, 34, 10, 24), 0.6 * g2(0, 90, 42, 8)])
        * bd_
        + 0.75 * pu
    ) * np.clip(0.75 + 0.55 * perlin(q, 0.16, 81, 3) + 0.35 * perlin(q, 0.45, 82, 2), 0.15, 1.4)
    flush = flush[:, None] * pal
    c = c * (1 - flush * np.array([0.03, 0.20, 0.17]))
    big = perlin(q, 0.035, 91, 2)
    mid = perlin(q, 0.11, 92, 2)
    sm = perlin(q, 0.33, 93, 3)
    tiny = perlin(q, 1.7, 94, 2)
    c = c * (
        1
        + big[:, None] * np.array([0.035, 0.06, 0.06])
        + mid[:, None] * np.array([0.03, 0.085, 0.075])
        + sm[:, None] * np.array([0.03, 0.065, 0.06])
        + tiny[:, None] * 0.028
    )
    bl = ss(0.12, 0.5, perlin(q, 0.22, 95, 2))[:, None] * pal
    c = c * (1 - bl * np.array([0.0, 0.13, 0.12]))
    pale = ss(0.2, 0.6, perlin(q, 0.28, 96, 2))[:, None] * pal
    c = c * (1 + pale * np.array([0.03, 0.07, 0.07]))
    vn = (f["vein"] * np.clip(0.85 + 0.5 * n1, 0.4, 1.2))[:, None]
    c = c * (
        1 - vn * np.array([0.27, 0.115, 0.045]) * (0.6 if name == "hand" else 0.38)
    )  # veins read mostly from relief; pigment only hints at them
    k_ = 1 - 0.78 * pal
    cr = f["crease"][:, None] * k_
    c = c * (1 - cr * np.array([0.07, 0.19, 0.17]))  # palm folds are read from relief, not pigment
    cav = np.clip(-hh, -0.05, 0.12)[:, None] * k_
    c = c * (1 - cav * np.array([0.7, 1.3, 1.2]))
    c = c * (
        1
        - f["net"][:, None] * np.array([0.012, 0.02, 0.02])
        - f["pore"][:, None] * np.array([0.12, 0.17, 0.17])
    )
    # sparse freckles on the sun side
    a1, _, r1 = worley(q, 0.16, 97)
    fr = (
        np.exp(-((a1 / (0.10 + 0.10 * r1)) ** 2) * 1.2)
        * (r1 > 0.62)
        * (1 - f["palm"])
        * (0.35 + 0.65 * ss(20, -60, q[:, 1]))
    )
    c = c * (1 - fr[:, None] * np.array([0.17, 0.27, 0.30]))
    a1, _, r1 = worley(q, 0.42, 98)
    fr = np.exp(-((a1 / 0.17) ** 2)) * (r1 > 0.7) * (1 - f["palm"])
    c = c * (1 - fr[:, None] * np.array([0.07, 0.12, 0.13]))
    im = np.zeros((res, res, 3), "f4")
    im[mask] = srgb(c)
    im = pad(im, mask)
    if name == "hand":
        nail_paint(im, 0)
    save(im, f"body_{name}_albedo.jpg", 88)
    # ---- packed: R cavity, G roughness, B scatter
    dry = f["red"] * (1 - f["palm"])
    ro = (
        0.50
        + 0.07 * dry
        - 0.05 * f["palm"]
        + 0.05 * n1
        + 0.035 * sm
        + 0.05 * f["net"]
        + 0.10 * f["crease"]
        - 0.025 * f.get("rid") * f["ridge"] * 0.6
    )
    ro = np.clip(ro, 0.34, 0.72)
    kp = 1 - 0.6 * f["palm"]
    cavv = np.clip(1 + (1.6 * np.minimum(hh, 0) - 0.25 * f["crease"]) * kp, 0.35, 1)
    thin = np.clip(X[:, 6:11].sum(1), 0, 1)
    sc = np.clip(0.55 + 0.35 * thin + 0.1 * f["palm"] - 0.15 * f["crease"], 0, 1)
    im[mask] = np.stack([cavv, ro, sc], 1)
    im = pad(im, mask)
    if name == "hand":
        nail_paint(im, 2)
    save(im, f"body_{name}_orm.jpg", 86)
