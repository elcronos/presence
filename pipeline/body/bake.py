"""Texture-space utilities: bake surface attributes, height->tangent normal, padding, saving."""

from common import *
import native
from PIL import Image
from scipy import ndimage as ndi


def tangents(P, T, uvT, N):
    """per-corner-uv triangles -> per tri Tu,Tv (dP/du,dP/dv)"""
    e1, e2 = P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]]
    d1, d2 = uvT[:, 1] - uvT[:, 0], uvT[:, 2] - uvT[:, 0]
    r = d1[:, 0] * d2[:, 1] - d1[:, 1] * d2[:, 0]
    r = np.where(abs(r) < 1e-14, 1e-14, r)
    Tu = (e1 * d2[:, 1:2] - e2 * d1[:, 1:2]) / r[:, None]
    Tv = (e2 * d1[:, :1] - e1 * d2[:, :1]) / r[:, None]
    return Tu, Tv


def weld(F, uvc):
    """unique (vertex,uv) -> vsrc, uv, Fnew"""
    k = np.concatenate([F.reshape(-1, 1), np.round(uvc.reshape(-1, 2) * 2**20)], 1).astype(np.int64)
    u, i, inv = np.unique(k, axis=0, return_index=True, return_inverse=True)
    return F.reshape(-1)[i], uvc.reshape(-1, 2)[i], inv.reshape(F.shape)


def vtan(P, T, uv, N):
    Tu, Tv = tangents(P, T, uv[T], N)
    a = np.zeros_like(P)
    b = np.zeros_like(P)
    ar = np.linalg.norm(np.cross(P[T[:, 1]] - P[T[:, 0]], P[T[:, 2]] - P[T[:, 0]]), axis=1)
    Tu = Tu / np.maximum(np.linalg.norm(Tu, axis=1, keepdims=True), 1e-12) * ar[:, None]
    Tv = Tv / np.maximum(np.linalg.norm(Tv, axis=1, keepdims=True), 1e-12) * ar[:, None]
    for k in range(3):
        for j in range(3):
            a[:, j] += np.bincount(T[:, k], Tu[:, j], len(P))
            b[:, j] += np.bincount(T[:, k], Tv[:, j], len(P))
    t = a - N * (a * N).sum(1, keepdims=True)
    l = np.linalg.norm(t, axis=1, keepdims=True)
    alt = np.cross(N, [0.0, 1, 0.03])
    t = np.where(
        l > 1e-9, t / np.maximum(l, 1e-12), alt / np.maximum(np.linalg.norm(alt, axis=1, keepdims=True), 1e-9)
    )
    w = np.where((np.cross(N, t) * b).sum(1) < 0, -1.0, 1.0)
    return np.concatenate([t, w[:, None]], 1)


def bake(uvT, cols, res):
    """uv v-up; image row 0 = v 1 (top). returns flat arrays for covered texels"""
    px = uvT.copy()
    px[..., 1] = 1 - px[..., 1]
    px *= res
    im, m = native.raster(px, np.concatenate(cols, 2), res, res)
    return im, m


def normal_from_height(Hmm, mask, tid, Tu, Tv, Ni, Ti, res):
    """Hmm height in mm (0 outside). Ni,Ti interpolated normal and tangent(4) images flattened at mask"""
    H = Hmm * 1e-3
    idx = ndi.distance_transform_edt(~mask, return_distances=False, return_indices=True)
    H = H[idx[0], idx[1]]
    Hu = np.zeros_like(H)
    Hv = np.zeros_like(H)
    Hu[:, 1:-1] = (H[:, 2:] - H[:, :-2]) * 0.5 * res
    Hv[1:-1] = -(H[2:] - H[:-2]) * 0.5 * res
    hu, hv, t = Hu[mask], Hv[mask], tid[mask]
    a, b = Tu[t], Tv[t]
    g11, g12, g22 = (a * a).sum(1), (a * b).sum(1), (b * b).sum(1)
    de = np.maximum(g11 * g22 - g12 * g12, 1e-20)
    c0 = (g22 * hu - g12 * hv) / de
    c1 = (g11 * hv - g12 * hu) / de
    G = a * c0[:, None] + b * c1[:, None]
    N = Ni / np.maximum(np.linalg.norm(Ni, axis=1, keepdims=True), 1e-9)
    T3 = Ti[:, :3] - N * (Ti[:, :3] * N).sum(1, keepdims=True)
    T3 /= np.maximum(np.linalg.norm(T3, axis=1, keepdims=True), 1e-9)
    Bt = np.cross(N, T3) * np.sign(Ti[:, 3:4])
    n = np.stack([-(G * T3).sum(1), -(G * Bt).sum(1), np.ones(len(G))], 1)
    return n / np.linalg.norm(n, axis=1, keepdims=True)


def pad(img, mask):
    i = ndi.distance_transform_edt(~mask, return_distances=False, return_indices=True)
    return img[i[0], i[1]]


def srgb(x):
    x = np.clip(x, 0, 1)
    return np.where(x < 0.0031308, 12.92 * x, 1.055 * x ** (1 / 2.4) - 0.055)


def lin(x):
    return np.where(x < 0.04045, x / 12.92, ((x + 0.055) / 1.055) ** 2.4)


def save(a, name, q=90, sub=0):
    a = (np.clip(a, 0, 1) * 255 + 0.5).astype("u1")
    im = Image.fromarray(a)
    f = OUT + name
    if name.endswith("webp"):
        im.save(f, quality=q, method=4)
    elif name.endswith("jpg"):
        im.save(f, quality=q, subsampling=sub, optimize=True)
    else:
        im.save(f, optimize=True)
    print(name, im.size, os.path.getsize(f) // 1024, "KB")
