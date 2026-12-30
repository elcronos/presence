import ctypes as C, subprocess, os, numpy as np

H = os.path.dirname(os.path.abspath(__file__))
so = os.path.join(H, "..", "..", "build", "body", "native.so")
os.makedirs(os.path.dirname(so), exist_ok=True)
if not os.path.exists(so) or os.path.getmtime(so) < os.path.getmtime(H + "/native.c"):
    subprocess.check_call(
        [
            "gcc",
            "-O3",
            "-march=native",
            "-ffast-math",
            "-fno-finite-math-only",
            "-fopenmp",
            "-shared",
            "-fPIC",
            "-w",
            H + "/native.c",
            "-o",
            so,
            "-lm",
        ]
    )
L = C.CDLL(so)
L.grid_new.restype = C.c_void_p
p = lambda a: a.ctypes.data_as(C.c_void_p)


def raster(uvpix, attr, w, h):
    """uvpix (nt,3,2) pixels, attr (nt,3,nc) -> img(h,w,nc), triid(h,w) (-1 empty)"""
    uvpix = np.ascontiguousarray(uvpix, "f4")
    attr = np.ascontiguousarray(attr, "f4")
    nc = attr.shape[2]
    img = np.zeros((h, w, nc), "f4")
    m = np.zeros((h, w), "i4")
    L.raster(len(attr), p(uvpix), p(attr), nc, w, h, p(img), p(m))
    return img, m - 1


class Grid:
    def __init__(s, V, T, cs=0.01):
        s.V = np.ascontiguousarray(V, "f8")
        s.T = np.ascontiguousarray(T, "i4")
        s.g = C.c_void_p(L.grid_new(len(s.V), p(s.V), len(s.T), p(s.T), C.c_double(cs)))

    def closest(s, P, r=0.1):
        P = np.ascontiguousarray(P, "f8")
        n = len(P)
        t = np.zeros(n, "i4")
        Q = np.zeros((n, 3))
        B = np.zeros((n, 3))
        L.grid_closest(s.g, n, p(P), C.c_double(r), p(t), p(Q), p(B))
        return t, Q, B

    def ray(s, O, Dr, tmax=1.0):
        O = np.ascontiguousarray(O, "f8")
        Dr = np.ascontiguousarray(np.broadcast_to(Dr, O.shape), "f8")
        n = len(O)
        t = np.zeros(n)
        i = np.zeros(n, "i4")
        B = np.zeros((n, 3))
        L.grid_ray(s.g, n, p(O), p(Dr), C.c_double(tmax), p(t), p(i), p(B))
        return t, i, B

    def __del__(s):
        try:
            L.grid_free(s.g)
        except Exception:
            pass


def perlin(P, scale=1.0, seed=1, oct=1):
    P = np.ascontiguousarray(np.asarray(P, "f4") * scale, "f4")
    o = np.zeros(len(P), "f4")
    t = np.zeros(len(P), "f4")
    a = 1.0
    for k in range(oct):
        L.perlin(C.c_long(len(P)), p(P), C.c_uint(seed + k * 17), p(t))
        o += a * t
        a *= 0.5
        if k < oct - 1:
            P = np.ascontiguousarray(P * 2.03 + 7.1, "f4")
    return o


def worley(P, scale=1.0, seed=1, jit=1.0):
    P = np.ascontiguousarray(np.asarray(P, "f4") * scale, "f4")
    o = np.zeros((len(P), 3), "f4")
    L.worley(C.c_long(len(P)), p(P), C.c_uint(seed), C.c_float(jit), p(o))
    return o[:, 0], o[:, 1], o[:, 2]
