"""Fabric, leather, hair, eye, low-detail skin textures from CC0 sources."""

from bake import *
from native import perlin, worley

PH = W + "ph/"
op = lambda f, m="RGB": Image.open(f).convert(m)


def fabric(src, out, col, var, q, nstr=1.0):
    a = lin(np.asarray(op(PH + f"{src}_Diffuse_2k.jpg")).astype("f4") / 255)
    lum = a @ np.array([0.3, 0.6, 0.1], "f4")
    r = lum / ndi.gaussian_filter(lum, 200, mode="wrap")
    r = np.clip(1 + (r - 1) * var, 0.4, 1.7)
    c = np.array(col, "f4") * r[..., None]
    c *= 1 + np.array([0.0, -0.012, -0.035]) * np.clip((1 - r) * 3, -1, 1)[..., None]
    save(srgb(c), f"body_{out}_albedo.webp", q)
    im = op(PH + f"{src}_nor_gl_2k.png")
    im.save(OUT + f"body_{out}_normal.jpg", quality=88, subsampling=0)
    ro = np.asarray(op(PH + f"{src}_Rough_2k.jpg", "L")).astype("f4") / 255
    ao = np.asarray(op(PH + f"{src}_AO_2k.jpg", "L")).astype("f4") / 255
    im = np.stack([ao, np.clip(ro, 0.6, 1), 0 * ao], -1)
    im = np.asarray(Image.fromarray((im * 255).astype("u1")).resize((1024, 1024), Image.LANCZOS)) / 255.0
    save(im, f"body_{out}_orm.jpg", 84)
    print(out, os.path.getsize(OUT + f"body_{out}_normal.jpg") // 1024)


fabric("rough_linen", "linen", (0.68, 0.635, 0.555), 1.15, 88)
fabric("terlenka", "twill", (0.235, 0.205, 0.165), 1.25, 88)
a = lin(np.asarray(op(PH + "brown_leather_Diffuse_1k.jpg")).astype("f4") / 255)
l = a @ np.array([0.3, 0.6, 0.1], "f4")
save(
    srgb(np.array([0.125, 0.052, 0.024], "f4") * (l / l.mean())[..., None] ** 0.8),
    "body_leather_albedo.webp",
    86,
)
op(PH + "brown_leather_nor_gl_1k.png").save(OUT + "body_leather_normal.jpg", quality=88, subsampling=0)
i = Image.open(MH + "hair/short02/short02_diffuse.png").convert("RGBA").resize((1024, 1024), Image.LANCZOS)
i.save(OUT + "body_hair_albedo.webp", quality=85)
import glob

f = sorted(glob.glob(MH + "eyebrows/eyebrow001/*.png"))[0]
Image.open(f).convert("RGBA").resize((256, 256), Image.LANCZOS).save(
    OUT + "body_brow_albedo.webp", quality=85
)
n = 512
y, x = np.mgrid[0:n, 0:n]
x = (x + 0.5) / n - 0.5
y = 0.5 - (y + 0.5) / n
r = np.hypot(x, y) * 2 * 180
t = np.arctan2(y, x)
p = np.stack([np.cos(t).ravel() * 9, np.sin(t).ravel() * 9, r.ravel() * 0.05], 1).astype("f4")
fi = perlin(p, 1.0, 3, 3).reshape(n, n)
c = np.ones((n, n, 3)) * [0.80, 0.76, 0.72]
k = np.clip((30 - r) / 2, 0, 1)[..., None]
c = (
    c * (1 - k)
    + k
    * np.array([0.10, 0.13, 0.12])
    * (1 + 0.5 * fi)[..., None]
    * (1 - 0.6 * np.clip((r - 25) / 5, 0, 1))[..., None]
)
k = np.clip(11 - r, 0, 1)[..., None]
c = c * (1 - k) + 0.004 * k
save(srgb(c), "body_eye_albedo.webp", 90)
s = lin(
    np.asarray(op(MH + "skins/young_caucasian_male2/young_lightskinned_male_diffuse2.png")).astype("f4") / 255
)
ref = np.median(s[1700:1980, 60:700][::4, ::4].reshape(-1, 3), 0)
tgt = lin(np.array([196, 154, 128]) / 255.0)
print("foot ratio", tgt / ref)
s = s * (0.25 + 0.75 * tgt / ref)
save(srgb(s), "body_skin_albedo.jpg", 88, 2)
# pore/line relief in the original uv layout (tileable statistics, metric only approximately)
n = 2048
y, x = np.mgrid[0:n, 0:n]
q = np.stack([x.ravel() * 0.45, y.ravel() * 0.45, 0 * x.ravel()], 1).astype("f4")
f1, f2, _ = worley(q, 0.55, 5)
g1, g2, _ = worley(q, 0.20, 6)
H = (
    -0.05 * np.exp(-(((f2 - f1) / 0.12) ** 2))
    - 0.05 * np.exp(-(((g2 - g1) / 0.07) ** 2))
    + 0.05 * perlin(q, 0.25, 7, 2)
).reshape(n, n)
gx, gy = np.gradient(H, axis=1) / 0.45, -np.gradient(H, axis=0) / 0.45
m = np.stack([-gx, -gy, np.ones_like(H)], -1)
m /= np.linalg.norm(m, axis=-1, keepdims=True)
save(m * 0.5 + 0.5, "body_skin_normal.jpg", 84)
