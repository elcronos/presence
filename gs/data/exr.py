"""Minimal reader for uncompressed scanline OpenEXR (what gen.py asks Blender to write)."""

import struct, numpy as np


def read(path):
    b = open(path, "rb").read()
    assert struct.unpack_from("<I", b, 0)[0] == 20000630, "not an EXR"
    p = 8
    attrs = {}

    def cstr(p):
        e = b.index(b"\0", p)
        return b[p:e].decode("latin1"), e + 1

    while b[p] != 0:
        n, p = cstr(p)
        t, p = cstr(p)
        sz = struct.unpack_from("<i", b, p)[0]
        p += 4
        attrs[n] = b[p : p + sz]
        p += sz
    p += 1
    assert attrs["compression"][0] == 0, "expected uncompressed EXR"
    x0, y0, x1, y1 = struct.unpack("<4i", attrs["dataWindow"])
    W, H = x1 - x0 + 1, y1 - y0 + 1
    c = attrs["channels"]
    q = 0
    ch = []
    while c[q] != 0:
        e = c.index(b"\0", q)
        name = c[q:e].decode()
        q = e + 1
        ch.append((name, struct.unpack_from("<i", c, q)[0]))
        q += 16
    sizes = {0: 4, 1: 2, 2: 4}
    dt = {0: "<u4", 1: "<f2", 2: "<f4"}
    out = {n: np.empty((H, W), np.float32) for n, _ in ch}
    for off in struct.unpack_from(f"<{H}Q", b, p):
        y = struct.unpack_from("<i", b, off)[0] - y0
        o = off + 8
        for n, t in ch:
            out[n][y] = np.frombuffer(b, dt[t], W, o)
            o += sizes[t] * W
    return out
