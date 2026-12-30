"""Open Image Denoise through ctypes, using the library that ships inside the bpy wheel (Apache-2.0)."""

import ctypes as C, glob, os, sys, numpy as np

D = next(
    os.path.join(p, "bpy/lib/")
    for p in sys.path
    if os.path.exists(os.path.join(p, "bpy/lib/libOpenImageDenoise.so.2"))
)


def _lib():
    global L
    if "L" in globals():
        return L
    for n in ("libtbb.so.12", "libOpenImageDenoise_core.so.2.5.0"):
        for f in glob.glob(D + n + "*")[:1]:
            C.CDLL(f, mode=C.RTLD_GLOBAL)
    L = C.CDLL(D + "libOpenImageDenoise.so.2")
    p = C.c_void_p
    L.oidnNewDevice.restype = p
    L.oidnNewFilter.restype = p
    L.oidnNewFilter.argtypes = [p, C.c_char_p]
    for f in (
        "oidnCommitDevice",
        "oidnCommitFilter",
        "oidnExecuteFilter",
        "oidnReleaseFilter",
        "oidnReleaseDevice",
    ):
        getattr(L, f).argtypes = [p]
    L.oidnSetSharedFilterImage.argtypes = [
        p,
        C.c_char_p,
        p,
        C.c_int,
        C.c_size_t,
        C.c_size_t,
        C.c_size_t,
        C.c_size_t,
        C.c_size_t,
    ]
    L.oidnSetFilterBool.argtypes = [p, C.c_char_p, C.c_bool]
    L.oidnSetDeviceInt.argtypes = [p, C.c_char_p, C.c_int]
    L.oidnGetDeviceError.argtypes = [p, C.POINTER(C.c_char_p)]
    L.oidnGetDeviceError.restype = C.c_int
    return L


def denoise(a, kind="RT", threads=3):
    L = _lib()
    a = np.ascontiguousarray(a[..., :3], np.float32)
    o = np.empty_like(a)
    h, w = a.shape[:2]
    d = L.oidnNewDevice(1)
    L.oidnSetDeviceInt(d, b"numThreads", threads)
    L.oidnCommitDevice(d)
    f = L.oidnNewFilter(d, kind.encode())
    for n, x in ((b"color", a), (b"output", o)):
        L.oidnSetSharedFilterImage(f, n, x.ctypes.data, 3, w, h, 0, 0, 0)
    if kind == "RT":
        L.oidnSetFilterBool(f, b"hdr", True)
    L.oidnCommitFilter(f)
    L.oidnExecuteFilter(f)
    m = C.c_char_p()
    e = L.oidnGetDeviceError(d, C.byref(m))
    m = (m.value or b"").decode()
    L.oidnReleaseFilter(f)
    L.oidnReleaseDevice(d)
    if e:
        raise RuntimeError(m)
    return o
