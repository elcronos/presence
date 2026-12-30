"""Dressing: the things people leave about, and a garden bed that has been growing for years. Applied to env.blend after house.py and
garden.py (python dress.py). Every object is tagged, so running it again replaces what it made."""

import sys
from garden import *
import sofa

TAG = "dressing"
r = random.Random(77)
CLOTH = (
    (0.62, 0.55, 0.42),
    (0.20, 0.25, 0.24),
    (0.70, 0.66, 0.58),
    (0.40, 0.16, 0.11),
    (0.17, 0.21, 0.30),
    (0.52, 0.47, 0.30),
    (0.10, 0.10, 0.10),
    (0.74, 0.60, 0.48),
    (0.33, 0.37, 0.27),
    (0.82, 0.80, 0.75),
    (0.46, 0.32, 0.20),
    (0.26, 0.16, 0.18),
)


def clothbook(x, y, z, th, h, dp, tint, rr, lean=0.0, flat=None):
    """A cloth-bound book standing at z..z+th: boards, rounded spine towards -x, joint grooves, hollow-backed page block, stamped title."""
    g = "interior"
    bt = 0.0026
    t2 = th / 2
    prof = []
    rd = min(0.32, th * 6) * th  # closed outline in (depth from the spine, thickness)
    for i in range(13):
        a = -math.pi / 2 + math.pi * i / 12
        prof.append((-rd * math.cos(a) + rd * 0.2, t2 * math.sin(a) * 1.0))
    out = (
        [(dp, -t2), (0.011, -t2), (0.007, -t2 + 0.0014), (0.003, -t2 + 0.0002)]
        + prof
        + [(0.003, t2 - 0.0002), (0.007, t2 - 0.0014), (0.011, t2), (dp, t2)]
    )
    inn = [(dp, t2 - bt), (0.006, t2 - bt), (0.0035, 0), (0.006, -t2 + bt), (dp, -t2 + bt)]
    ring = out + inn
    n = len(ring)
    M = (
        Matrix.Translation(P(x - dp / 2, y, z + t2))
        @ Matrix.Rotation(lean, 4, "X")
        @ Matrix.Rotation(rr.uniform(-0.022, 0.022), 4, "Z")
    )
    if flat is not None:
        M = flat

    def solid(rg, y0, y1, m, nm, tn, k):
        bm = bmesh.new()
        uv = bm.loops.layers.uv.verify()
        q = len(rg)
        ou = rr.random()
        L = [0]
        for i in range(q):
            L.append(L[-1] + math.dist(rg[i], rg[(i + 1) % q]))
        A = [[bm.verts.new((a, -b, yy)) for a, b in rg] for yy in (y0, y1)]
        for i in range(q):
            i2 = (i + 1) % q
            f = bm.faces.new((A[0][i], A[0][i2], A[1][i2], A[1][i]))
            for l, (u, v) in zip(f.loops, ((L[i], y0), (L[i + 1], y0), (L[i + 1], y1), (L[i], y1))):
                l[uv].uv = (u * k + ou, v * k)
        return bm, A, uv

    def done(bm, m, nm, tn, ang=0.6):
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
        bm.transform(M)
        o = finish(nm, bm, m, g, True)
        me = o.data
        me.set_sharp_from_angle(angle=ang)
        for a in [a for a in me.color_attributes if a.name == "tint"]:
            me.color_attributes.remove(a)
        c = me.color_attributes.new("tint", "FLOAT_COLOR", "CORNER")
        c.data.foreach_set("color", np.tile(np.array([*tn, 1], np.float32), len(me.loops)))
        return o

    bm, A, uv = solid(ring, 0, h, "linen", "dr_book", tint, 2.6)
    for r_ in A:  # end faces as three strips so no polygon is concave
        (
            bm.faces.new([r_[k] for k in range(len(out))][0:4] + [r_[n - 1], r_[n - 2]][::-1][::-1])
            if False
            else None
        )
        o_ = r_[: len(out)]
        i_ = r_[len(out) :]
        bm.faces.new((o_[0], o_[1], i_[3], i_[4]))
        bm.faces.new((o_[-1], i_[0], i_[1], o_[-2]))
        s_ = o_[1:-1]
        c_ = i_[1:4]
        mid = len(s_) // 2
        for a in range(len(s_) - 1):
            tgt = c_[2] if a < mid // 2 else c_[1] if a < mid + mid // 2 else c_[0]
            bm.faces.new((s_[a], s_[a + 1], tgt))
        bm.faces.new((s_[mid // 2], c_[1], c_[2]))
        bm.faces.new((s_[mid + mid // 2], c_[0], c_[1]))
    done(bm, "linen", "dr_book", tint)
    pg = [
        (dp - 0.004 - 0.0025 * math.cos(math.pi * (i / 8 - 0.5)), (-t2 + bt) + (th - 2 * bt) * i / 8)
        for i in range(9)
    ] + [(0.0045, t2 - bt), (0.0045, -t2 + bt)]
    bm, A, uv = solid(pg, 0.003, h - 0.003, "paper", "dr_book_pages", (1, 1, 1), 1)
    [bm.faces.new(r_) for r_ in A]
    v = rr.uniform(0.80, 0.98)
    done(bm, "paper", "dr_book_pages", (v, v * 0.97, v * 0.90))
    if th > 0.013:  # stamped title and rule on the spine
        fo = (
            rr.choice(((0.95, 0.80, 0.45), (0.95, 0.93, 0.88), (0.16, 0.15, 0.14)))
            if sum(tint) < 1.5
            else (0.18, 0.16, 0.15)
        )

        def mark(y0, y1, w):
            bm = bmesh.new()
            uv = bm.loops.layers.uv.verify()
            V = []
            for k in range(5):
                a = (k / 4 - 0.5) * 2 * w
                b = t2 * a
                V.append(
                    [
                        bm.verts.new((-rd * math.sqrt(max(0, 1 - a * a)) + rd * 0.2 - 0.00025, -b, yy))
                        for yy in (y0, y1)
                    ]
                )
            for k in range(4):
                f = bm.faces.new((V[k][0], V[k][1], V[k + 1][1], V[k + 1][0]))
                for l in f.loops:
                    l[uv].uv = (l.vert.co.y, l.vert.co.z)
            done(bm, "paper", "dr_book_title", fo)

        yy = h * rr.uniform(0.80, 0.88)
        mark(yy, yy + 0.0012, 0.62)
        mark(h * 0.10, h * 0.10 + 0.0012, 0.62)
        yy -= 0.012
        while yy > h * rr.uniform(0.36, 0.5):
            L_ = rr.uniform(0.0022, 0.0052)
            mark(yy - L_, yy, rr.uniform(0.20, 0.30))
            yy -= L_ + rr.uniform(0.0012, 0.0022) + (0.006 if rr.random() < 0.14 else 0)


def shelfbooks(x, y, z0, z1, n0, face=-1, seed=1, titles=()):
    """A run of books along z with the spines to the room: each scanned title at most once, the rest cloth-bound, sizes and depths mixed."""
    rr = random.Random(seed)
    p = B + "models/decorative_book_set_01/decorative_book_set_01.blend"
    with bpy.data.libraries.load(p) as (s, d):
        q = sorted(n for n in s.objects if "hardcover" in n)
        d.objects = [q[i] for i in titles]
    src = list(d.objects)
    z = z0
    cl = list(CLOTH)
    rr.shuffle(cl)
    k = 0
    since = 0
    while z < z1:
        if src and since >= rr.choice((2, 3, 4)):
            o = src.pop()
            since = 0
            me = o.data.copy()
            bpy.data.objects.remove(o)
            c = np.array([v.co[:] for v in me.vertices])
            lo, hi = c.min(0), c.max(0)
            e = hi - lo
            t = int(np.argmin(e))
            s_ = rr.uniform(0.84, 1.08)
            me.transform(Matrix.Translation(-Vector((lo + hi) / 2)))
            if t == 0:
                me.transform(Matrix.Rotation(math.pi / 2, 4, "Z"))
                th, dp = e[0], e[1]
            else:
                th, dp = e[1], e[0]
            if face < 0:
                me.transform(Matrix.Rotation(math.pi, 4, "Z"))
            me.transform(Matrix.Scale(s_, 4))
            th *= s_
            dp *= s_
            h = e[2] * s_
            me.transform(
                Matrix.Translation(P(5.30 + dp / 2 + rr.uniform(-0.006, 0.012), y + h / 2, z + th / 2))
                @ Matrix.Rotation(rr.uniform(-0.02, 0.02), 4, "Z")
            )
            b = bpy.data.objects.new("dr_book", me)
            col("interior").objects.link(b)
            a = me.color_attributes.new("tint", "FLOAT_COLOR", "CORNER")
            a.data.foreach_set("color", np.tile(np.array([0.74, 0.71, 0.66, 1], np.float32), len(me.loops)))
            b["lm"] = True
            b["mat"] = "ph:book"
        else:
            th = rr.choice((0.009, 0.014, 0.018, 0.022, 0.028, 0.036)) * rr.uniform(0.85, 1.15)
            h = rr.choice((0.180, 0.205, 0.215, 0.235, 0.262, 0.285)) * rr.uniform(0.97, 1.03)
            dp = min(0.185, h * rr.uniform(0.64, 0.76))
            front = 5.285 + rr.uniform(0, 0.022)
            clothbook(front + dp / 2, y, z, th, h, dp, cl[k % len(cl)], rr)
            k += 1
            since += 1
        z += th + rr.uniform(0.0003, 0.0016)
    lean = 0.20
    h = 0.225
    clothbook(
        5.375,
        y + 0.001,
        z + math.sin(lean) * h * 0.0 + 0.003 + math.sin(lean) * h,
        0.017,
        h,
        0.155,
        cl[k % len(cl)],
        rr,
        lean=lean,
    )  # the last one has slumped against the rest
    for o in src:
        bpy.data.objects.remove(o)
    return z


def twigs():
    """The branches in reach: crooked where buds have grown, with leaves that curl, twist and differ in size."""
    me = bpy.data.objects["fallen"].data
    n = len(me.vertices)
    c = np.empty(n * 4, np.float32)
    me.color_attributes["tint"].data.foreach_get("color", c)
    c = c.reshape(-1, 4)  # dry leaves: dull browns, not pale flakes
    R_ = np.random.default_rng(12)
    k = np.arange(n) // 10
    m = k.max() + 1
    c[:, :3] = (
        np.array((0.105, 0.070, 0.034))
        * (R_.lognormal(0, 0.35, m)[k][:, None])
        * np.c_[np.ones(m), R_.uniform(0.85, 1.1, m), R_.uniform(0.7, 1.2, m)][k]
    )
    me.color_attributes["tint"].data.foreach_set("color", c.astype(np.float32).ravel())
    for nm in ("olive_wood", "olive_leaves"):
        me = bpy.data.objects[nm].data
        n = len(me.vertices)
        c = np.empty(n * 3, np.float32)
        me.vertices.foreach_get("co", c)
        c = c.reshape(-1, 3)
        w = np.empty(n * 4, np.float32)
        me.attributes["wind"].data.foreach_get("color", w)
        w = w.reshape(-1, 4)
        if nm == "olive_leaves":
            i = 0
            R_ = np.random.default_rng(31)
            done = 0
            while i < n:
                t = w[i, 3] > 0
                m = 22 if t else 10
                if i + m > n or abs(w[i + m - 1, 1] - 1) > 1e-4 or abs(w[i, 1]) > 1e-4:
                    break  # past the leaves, into the stems
                if t:
                    q = c[i : i + m].copy()
                    f = w[i : i + m, 1:2]
                    b = q[1]
                    d = q[21] - b
                    L = np.linalg.norm(d)
                    d /= L
                    s = q[11] - q[9]
                    s -= d * (s @ d)
                    s /= np.linalg.norm(s) + 1e-9
                    nn = np.cross(s, d)
                    r = q - b
                    a = r @ d
                    x = r @ s
                    y = r @ nn
                    k = R_.uniform(0.72, 1.22)
                    tw = R_.normal(0, 0.55) * f[:, 0] ** 1.5
                    x, y = x * np.cos(tw) - y * np.sin(tw), x * np.sin(tw) + y * np.cos(tw)
                    x = x + R_.normal(0, 0.10) * L * f[:, 0] ** 2
                    y = (
                        y
                        + R_.normal(-0.03, 0.11) * L * f[:, 0] ** 2
                        + np.where(np.arange(m) % 3 == 1, 0, 1)
                        * 0.0007
                        * np.sin(f[:, 0] * R_.uniform(7, 13) + R_.uniform(0, 6))
                    )
                    c[i : i + m] = b + (a[:, None] * d + x[:, None] * s + y[:, None] * nn) * k
                    done += 1
                i += m
            print("shaped leaves", done)
        if nm == "olive_wood":  # each branch in reach thins to a twig instead of ending in a stub
            for b in range(8):
                m = np.where((np.round(w[:, 2] * 8).astype(int) - 1 == b) & (w[:, 3] > 0))[0]
                us, iv = np.unique(np.round(w[m, 3], 3), return_inverse=True)
                cen = np.stack([np.bincount(iv, c[m, a]) / np.bincount(iv) for a in range(3)], 1)
                c[m] = cen[iv] + (c[m] - cen[iv]) * (1 - 0.72 * w[m, 3:4] ** 1.2)
        u = w[:, 3]
        t = u > 0
        br = np.round(w[:, 2] * 8).astype(int) - 1
        o = np.zeros_like(c)
        for b in range(8):
            R_ = np.random.default_rng(100 + b)
            m = t & (br == b)
            if not m.any():
                continue
            kn = np.r_[0, np.cumsum(R_.uniform(0.7, 1.3, 7))]
            kn /= kn[-1]
            e = np.sin(np.pi * np.clip(kn, 0, 1)) ** 0.6
            e[[0, -1]] = 0
            for ax, am in ((0, 0.017), (1, 0.017), (2, 0.010)):
                o[m, ax] = np.interp(u[m], kn, R_.choice((-1, 1), 8) * R_.uniform(0.35, 1, 8) * am * e)
        me.vertices.foreach_set("co", (c + o).ravel())
        me.update()


def interior():
    g = "interior"
    NEW = set(bpy.data.objects)
    # oak shelves on the bare wall opposite the art, with books, a vase and a framed picture
    for y, a, b in ((1.16, 1.55, 3.55), (1.56, 1.55, 3.55)):
        box("dr_shelf", (5.26, y - 0.034, a), (5.5, y, b), "oak_cab", g, bev=0.0015)
    shelfbooks(5.385, 1.16, 1.95, 2.62, 0, face=-1, seed=2, titles=(0, 2, 5))
    shelfbooks(5.385, 1.56, 2.72, 3.16, 0, face=-1, seed=5, titles=(3, 6))
    append("ceramic_vase_02", (5.37, 1.56, 1.95), 0.7, 0.8, name="dr_vase")
    append("standing_picture_frame_01", (5.38, 1.16, 3.18), -math.pi / 2 + 0.25, 1.0, name="dr_frame")
    lathe(
        "dr_bowl",
        [
            (0, 0.004),
            (0.045, 0.005),
            (0.085, 0.024),
            (0.105, 0.052),
            (0.107, 0.052),
            (0.088, 0.020),
            (0.047, 0),
            (0, 0),
        ],
        (5.37, 1.56, 2.36),
        "planter",
        g,
        n=64,
    )
    append("wicker_basket_01", (-5.26, 0.40, 2.05), math.pi / 2 + 0.08, 1.05, name="dr_basket")
    append("standing_picture_frame_01", (0.27, 0.66, 6.80), math.pi + 0.35, 0.95, name="dr_frame")
    # folded linen in the basket
    for i, (h, m) in enumerate(((0.045, "linen"), (0.040, "linen_grey"), (0.036, "linen"))):
        box(
            "dr_cloth",
            (-5.26 - 0.115, 0.425 + i * 0.040, 2.05 - 0.155 + i * 0.006),
            (-5.26 + 0.115, 0.425 + i * 0.040 + h, 2.05 + 0.155 - i * 0.005),
            m,
            g,
            bev=0.016,
            seg=4,
            yaw=0.05 * i,
        )

    # a hand-woven rug with body: 11 mm pile, bound edge, one corner not quite flat
    def rg(u, v):
        x, z = -2.75 + u * 3.5 + 0.006 * math.sin(v * 17), 1.75 + v * 2.35 + 0.007 * math.sin(u * 21)
        e = min(u * 3.5, (1 - u) * 3.5, v * 2.35, (1 - v) * 2.35)
        h = (
            0.0105 * min(1, (e + 0.0001) / 0.008) ** 0.4
            + 0.0016 * math.sin(u * 31 + v * 9) * math.sin(v * 23) * min(1, e / 0.05)
            + 0.016 * math.exp(-((u * 3.5) ** 2 + (v * 2.35) ** 2) / 0.012)
        )
        return (x, max(0.0006, h) if e > 1e-6 else 0.0006 + (0.012 if u < 0.02 and v < 0.02 else 0), z)

    us = lambda n: [0, 0.0012, 0.0025, 0.005] + [i / n for i in range(1, n)] + [0.995, 0.9975, 0.9988, 1]
    A, Bq = us(110), us(74)
    bm = bmesh.new()
    uv = bm.loops.layers.uv.verify()
    V = [[bm.verts.new(P(*rg(a, b))) for a in A] for b in Bq]
    for j in range(len(Bq) - 1):
        for i in range(len(A) - 1):
            f = bm.faces.new((V[j][i], V[j + 1][i], V[j + 1][i + 1], V[j][i + 1]))
            for l in f.loops:
                l[uv].uv = (l.vert.co.x, l.vert.co.y)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    finish("rug_woven", bm, "rug", g, True)
    # table edge: grain runs round the rim instead of smearing down it
    o = bpy.data.objects.get("ct_top")
    if o:
        me = o.data
        uvl = me.uv_layers[0].data
        c = P(-1.0, 0, 2.95)
        for p in me.polygons:
            if abs(p.normal.z) < 0.92:
                q = [me.vertices[me.loops[li].vertex_index].co for li in p.loop_indices]
                an = [math.atan2(v.y - c.y, v.x - c.x) for v in q]
                m0 = an[0]
                for li, v, t in zip(p.loop_indices, q, an):
                    t = m0 + ((t - m0 + math.pi) % (2 * math.pi) - math.pi)
                    uvl[li].uv = (t * 0.50, v.z * 1.0 + 0.3)
    # coffee table: reading glasses left on the magazines, remote control
    o = append("round_spectacles", (-1.285, 0.3880, 2.90), 0.6, 1.0, name="dr_specs")
    me = o.data
    bad = [i for i, m in enumerate(me.materials) if "glass" in m.name]
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.material_index in bad], context="FACES")
    bm.to_mesh(me)
    bm.free()
    box("dr_remote", (-0.755, 0.3602, 3.045), (-0.720, 0.374, 3.215), "rubber", g, bev=0.004, seg=3, yaw=0.5)
    # power points, thermostat, lamp flex along the skirting
    for a, b in (
        ((0.72, 0.24, 6.991), (0.836, 0.31, 7)),
        ((-5.5, 0.24, 1.18), (-5.491, 0.31, 1.296)),
        ((5.491, 0.24, 1.10), (5.5, 0.31, 1.216)),
    ):
        box("dr_gpo", a, b, "plastic_white", g, bev=0.003)
    for i in (0, 1):
        box(
            "dr_rock",
            (0.742 + i * 0.058, 0.281, 6.988),
            (0.758 + i * 0.058, 0.300, 6.992),
            "plastic_white",
            g,
            bev=0.001,
        )
        for dx, dy in ((-0.006, 0.012), (0.006, 0.012), (0, -0.001)):
            box(
                "dr_slot",
                (0.750 + i * 0.058 + dx - 0.0012, 0.255 + dy - 0.004, 6.9905),
                (0.750 + i * 0.058 + dx + 0.0012, 0.255 + dy + 0.004, 6.9912),
                "dark_gap",
                g,
                bev=0,
            )
    box("dr_stat", (-3.56, 1.34, 6.984), (-3.44, 1.42, 7), "plastic_white", g, bev=0.004)
    box("dr_statd", (-3.535, 1.362, 6.9832), (-3.465, 1.402, 6.985), "black_glass", g, bev=0.0005)
    q = [
        (-2.66, 0.016, 4.75),
        (-2.70, 0.006, 4.95),
        (-2.86, 0.0055, 5.3),
        (-2.95, 0.0055, 5.8),
        (-2.90, 0.0055, 6.35),
        (-2.92, 0.0055, 6.8),
        (-2.95, 0.007, 6.955),
        (-2.95, 0.06, 6.972),
        (-2.95, 0.25, 6.975),
    ]
    C = []
    for i in range(len(q) - 1):
        a, b, c, d = [np.array(q[k]) for k in (max(i - 1, 0), i, i + 1, min(i + 2, len(q) - 1))]
        for t in np.arange(0, 1, 0.125):
            C.append(
                tuple(
                    0.5
                    * (
                        (2 * b)
                        + (c - a) * t
                        + (2 * a - 5 * b + 4 * c - d) * t * t
                        + (3 * b - a - 3 * c + d) * t**3
                    )
                )
            )
    tube("dr_flex", C, 0.0032, "rubber", g, n=8)
    box("dr_gpo", (-3.01, 0.24, 6.991), (-2.894, 0.31, 7), "plastic_white", g, bev=0.003)
    box("dr_plug", (-2.968, 0.255, 6.955), (-2.932, 0.295, 6.991), "rubber", g, bev=0.006, seg=3)
    # kitchen: finished cabinet sides, and what stands on a used bench
    w = (5.5 - 1.2 - 0.02) / 7
    zf = 6.4
    for x in (1.2 + 0.02 + 2 * w, 1.2 + 0.02 + 6 * w - 0.018):
        box(
            "dr_side",
            (x, 0.90, zf + 0.001),
            (x + 0.018, 2.56, 6.999),
            "oak_cab",
            g,
            bev=0.001,
            rot=math.pi / 2,
        )
    y = 0.90
    lathe(
        "dr_oil",
        [
            (0, 0),
            (0.030, 0),
            (0.034, 0.004),
            (0.034, 0.150),
            (0.026, 0.185),
            (0.0135, 0.205),
            (0.0125, 0.245),
            (0.0155, 0.247),
            (0.0155, 0.262),
            (0, 0.263),
        ],
        (2.98, y, 6.82),
        "black_glass",
        g,
        n=48,
    )
    lathe(
        "dr_jar",
        [
            (0, 0),
            (0.045, 0),
            (0.049, 0.004),
            (0.049, 0.10),
            (0.046, 0.106),
            (0.050, 0.107),
            (0.050, 0.122),
            (0.044, 0.126),
            (0, 0.127),
        ],
        (3.02, y, 6.70),
        "ceramic",
        g,
        n=56,
    )
    lathe(
        "dr_crock",
        [
            (0, 0.004),
            (0.050, 0.004),
            (0.054, 0.0),
            (0.057, 0.004),
            (0.058, 0.15),
            (0.0555, 0.153),
            (0.053, 0.15),
            (0.052, 0.01),
            (0, 0.012),
        ],
        (4.12, y, 6.84),
        "planter",
        g,
        n=64,
    )
    for k in range(6):
        a = k * 1.05 + 0.3
        tx, tz = 0.030 * math.cos(a), 0.030 * math.sin(a)
        H = 0.27 + 0.018 * (k % 3)
        m = ("walnut", "oak_cab", "brushed")[k % 3]
        c = (4.12 + tx * 1.9, y + H, 6.84 + tz * 1.5)
        tube(
            "dr_ut",
            [(4.12 - tx * 0.8, y + 0.02, 6.84 - tz * 0.8), (4.12 + tx, y + 0.15, 6.84 + tz * 0.9), c],
            0.0045,
            m,
            g,
            n=10,
        )
        o = lathe(
            "dr_uth",
            [(0, 0), (0.013, 0.006), (0.0235, 0.028), (0.021, 0.052), (0.010, 0.066), (0, 0.068)],
            (0, 0, 0),
            m,
            g,
            n=20,
        )
        o.matrix_world = (
            Matrix.Translation(P(*c)) @ Matrix.Rotation(a, 4, "Z") @ Matrix.Scale(0.28, 4, (1, 0, 0))
        )
        bpy.context.view_layer.update()
        o.data.transform(o.matrix_world)
        o.matrix_world = Matrix.Identity(4)
    # kettle on the cooktop
    kx, kz = 3.36, 6.74
    lathe(
        "dr_kettle",
        [
            (0, 0.0),
            (0.082, 0),
            (0.090, 0.006),
            (0.093, 0.03),
            (0.088, 0.085),
            (0.070, 0.125),
            (0.046, 0.142),
            (0.044, 0.146),
            (0.020, 0.153),
            (0.012, 0.158),
            (0.011, 0.168),
            (0.016, 0.174),
            (0.014, 0.184),
            (0, 0.186),
        ],
        (kx, 0.906, kz),
        "steel_black",
        g,
        n=72,
    )
    tube(
        "dr_spout",
        [(kx - 0.075, 0.975, kz), (kx - 0.110, 1.000, kz), (kx - 0.128, 1.035, kz), (kx - 0.150, 1.052, kz)],
        0.012,
        "steel_black",
        g,
        n=16,
        rad=[0.018, 0.014, 0.011, 0.009],
    )
    tube(
        "dr_khandle",
        [
            (kx + 0.068, 1.025, kz),
            (kx + 0.095, 1.085, kz),
            (kx + 0.055, 1.135, kz),
            (kx - 0.02, 1.140, kz),
            (kx - 0.062, 1.105, kz),
            (kx - 0.066, 1.035, kz),
        ],
        0.0055,
        "walnut",
        g,
        n=12,
    )
    # tea towel over the oven rail
    a0 = 1.2 + 0.02 + w + 0.17
    pr = [
        (6.392, 0.80),
        (6.386, 0.95),
        (6.381, 1.08),
        (6.372, 1.140),
        (6.360, 1.1585),
        (6.346, 1.150),
        (6.340, 1.10),
        (6.337, 0.93),
        (6.336, 0.70),
    ]
    Q = [np.array(p) for p in pr]

    def tw(u, v):
        t = u * (len(Q) - 1)
        i = min(int(t), len(Q) - 2)
        f = t - i
        z, yy = Q[i] * (1 - f) + Q[i + 1] * f
        hang = abs(u - 0.47) * 2
        s = (v - 0.5) * 0.34 * (1 - 0.10 * hang)
        return (
            a0 + 0.17 + s + 0.004 * math.sin(u * 9),
            yy + 0.004 * math.sin(v * 5) * hang,
            z
            - (
                0.010 * hang * (math.sin(v * 15 + u * 1.5) + 0.4 * math.sin(v * 31)) + 0.004
                if u > 0.5
                else -0.001
            ),
        )

    grid("dr_towel", 70, 60, tw, lambda u, v: (u * 0.85, v * 0.34), "linen_grey", g).modifiers.new(
        "s", "SOLIDIFY"
    ).thickness = 0.0016
    # soap and a folded cloth at the sink; keys, letters on the island
    lathe(
        "dr_soap",
        [
            (0, 0),
            (0.030, 0),
            (0.033, 0.003),
            (0.033, 0.105),
            (0.026, 0.120),
            (0.012, 0.126),
            (0.012, 0.140),
            (0.006, 0.141),
            (0.006, 0.165),
            (0, 0.166),
        ],
        (3.80, 0.92, 4.94),
        "ceramic_dark",
        g,
        n=48,
    )
    tube(
        "dr_pump",
        [(3.80, 1.084, 4.94), (3.80, 1.089, 4.925), (3.80, 1.084, 4.90)],
        0.0045,
        "ceramic_dark",
        g,
        n=10,
    )
    for i, (ww, dd, yw, m) in enumerate(
        ((0.22, 0.11, 0.25, "paper"), (0.235, 0.120, 0.10, "paper"), (0.21, 0.148, 0.42, "book_a"))
    ):
        box(
            "dr_mail",
            (4.08 - ww / 2, 0.9203 + i * 0.0016, 4.60 - dd / 2),
            (4.08 + ww / 2, 0.9215 + i * 0.0016, 4.60 + dd / 2),
            m,
            g,
            bev=0.0002,
            yaw=yw,
            smooth=False,
        )
    # a second, taller plant in the empty corner by the glass on the kitchen side
    px, pz = 4.98, 0.62
    lathe(
        "dr_pot",
        [
            (0, 0),
            (0.170, 0),
            (0.186, 0.004),
            (0.194, 0.014),
            (0.222, 0.33),
            (0.225, 0.392),
            (0.224, 0.402),
            (0.218, 0.405),
            (0.209, 0.402),
            (0.206, 0.39),
            (0.200, 0.34),
            (0, 0.335),
        ],
        (px, 0, pz),
        "planter",
        g,
        n=96,
    )
    with bpy.data.libraries.load(B + "models/pachira_aquatica_01/pachira_aquatica_01.blend") as (s, d):
        d.objects = ["pachira_aquatica_01_bark_d", "pachira_aquatica_01_leaves_d"]
    old = [o for o in bpy.data.objects if o.name.startswith("plant_a")][0]
    for o in d.objects:
        me = o.data
        me.transform(o.matrix_world)
        a = (
            me.color_attributes.new("tint", "FLOAT_COLOR", "CORNER")
            if "tint" not in me.color_attributes
            else me.color_attributes["tint"]
        )
        a.data.foreach_set("color", np.tile(np.array([0.92, 0.96, 0.86, 1], np.float32), len(me.loops)))
    c = np.concatenate([np.array([v.co[:] for v in o.data.vertices]) for o in d.objects[:1]])
    lo = c.min(0)
    b0 = c[c[:, 2] < lo[2] + 0.05].mean(0)
    for i, o in enumerate(d.objects):
        o.data.transform(
            Matrix.Translation(P(px, 0.325, pz))
            @ Matrix.Rotation(2.2, 4, "Z")
            @ Matrix.Scale(0.86, 4)
            @ Matrix.Translation((-b0[0], -b0[1], -lo[2]))
        )
        o.matrix_world = Matrix.Identity(4)
        o.parent = None
        o.name = f"plant_a_{i}"
        col(g).objects.link(o)
        o["lm"] = False
        o["mat"] = "ph:pachira"
    for o in set(bpy.data.objects) - NEW:
        o[TAG] = 1


CX, CZ = -3.3, -5.2


def mulchring(x, z):
    return math.hypot(x - CX, z - CZ) < 0.62 + 0.10 * math.sin(
        3 * math.atan2(z - CZ, x - CX) + 0.7
    ) + 0.05 * math.sin(7 * math.atan2(z - CZ, x - CX))


def exterior():
    g = "exterior"
    NEW = set(bpy.data.objects)
    R.seed(4242)
    # steel edging follows the bed line
    n = 0

    def edge(pts):
        bm = bmesh.new()
        uv = bm.loops.layers.uv.verify()
        q = []
        for i, (x, z) in enumerate(pts):
            a, b = pts[max(i - 1, 0)], pts[min(i + 1, len(pts) - 1)]
            tx, tz = b[0] - a[0], b[1] - a[1]
            l = math.hypot(tx, tz)
            nx, nz_ = -tz / l * 0.003, tx / l * 0.003
            y = lawnH(x, z)
            q.append(
                [
                    bm.verts.new(P(x + s * nx, y + h, z + s * nz_))
                    for s, h in ((-1, -0.05), (-1, 0.017), (1, 0.017), (1, -0.05))
                ]
            )
        for a, b in zip(q, q[1:]):
            for k in range(3):
                bm.faces.new((a[k], a[k + 1], b[k + 1], b[k]))
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        boxuv(bm)
        finish("dr_edge", bm, "alu_dark", g, False)

    L = lambda z: -5.75 + 0.18 * math.sin(z * 0.9 + 0.5) + 0.08 * math.sin(z * 2.3)
    Rr = lambda z: 5.45 + 1.3 * (0.18 * math.sin(z * 0.9 + 0.5) + 0.08 * math.sin(z * 2.3))
    Bk = lambda x: -9.0 + 0.25 * math.sin(x * 0.7 + 1) + 0.1 * math.sin(x * 1.9)
    zs = np.linspace(-3.02, -9.4, 90)
    pl = [(L(z), z) for z in zs if z > Bk(L(z))]
    prr = [(Rr(z), z) for z in zs if z > Bk(Rr(z))]
    xs = np.linspace(pl[-1][0], prr[-1][0], 130)
    edge(pl)
    edge([(x, Bk(x)) for x in xs])
    edge(prr)
    # bark chips: overlapping flakes give the beds relief instead of a flat soil picture
    V = []
    F = []
    Tn = []

    def chip(x, z, y0, s):
        a = R.random() * 6.283
        L_ = s * R.uniform(0.7, 1.6)
        W = s * R.uniform(0.28, 0.6)
        H = s * R.uniform(0.10, 0.24)
        M = (
            Matrix.Translation(P(x, y0 + H * 0.4, z))
            @ Matrix.Rotation(a, 3, "Z").to_4x4()
            @ Matrix.Rotation(R.gauss(0, 0.33), 4, "X")
            @ Matrix.Rotation(R.gauss(0, 0.33), 4, "Y")
        )
        k = len(V)
        c = R.uniform(0.55, 1.5)
        tt = (c * R.uniform(0.95, 1.15), c, c * R.uniform(0.78, 0.98))
        P_ = [(-0.5, -0.4, 0), (0.42, -0.5, 0), (0.5, 0.38, 0), (-0.38, 0.5, 0)]
        for top in (0, 1):
            for u, v, _ in P_:
                V.append(
                    tuple(
                        M
                        @ Vector(
                            (
                                u * L_ * (1 - 0.12 * top) + R.gauss(0, 0.05) * L_,
                                v * W * (1 - 0.15 * top) + R.gauss(0, 0.06) * W,
                                (top - 0.5) * H,
                            )
                        )
                    )
                )
                Tn.append(tt)
        F.extend(
            [(k + 4, k + 5, k + 6, k + 7)]
            + [(k + i, k + (i + 1) % 4, k + 4 + (i + 1) % 4, k + 4 + i) for i in range(4)]
        )

    N = 0
    while N < 15000:
        x, z = R.uniform(-6.98, 6.98), R.uniform(-10.24, -3.02)
        ring = mulchring(x, z)
        if not (bedf(x, z) or ring):
            continue
        if ring and not bedf(x, z) and math.hypot(x - CX, z - CZ) < 0.2:
            continue
        N += 1
        chip(
            x,
            z,
            lawnH(x, z) + (0.018 if bedf(x, z) else -0.004) + R.random() ** 2 * 0.014,
            R.uniform(0.014, 0.042),
        )
    me = bpy.data.meshes.new("dr_chips")
    me.from_pydata(V, [], F)
    me.update()
    uvl = me.uv_layers.new(name="UVMap")
    li = np.empty(len(me.loops), np.int32)
    me.loops.foreach_get("vertex_index", li)
    vv = np.array(V)[li]
    uvl.data.foreach_set("uv", (vv[:, :2] * 1.0 + vv[:, 2:] * 0.7).ravel().astype(np.float32))
    o = finish_me("veg_chips", me, "soil", "plants", False)
    o["lm"] = False
    o["base_y"] = 0
    me.color_attributes["tint"].data.foreach_set(
        "color", np.c_[np.array(Tn)[li] * 1.5, np.ones(len(li))].astype(np.float32).ravel()
    )
    # planting: more species, small in front of large, crossing one another
    dl = ["didelta_spinosa_medium_LOD2", "didelta_spinosa_small_LOD1", "didelta_spinosa_large_LOD2"]
    sb = ["searsia_burchellii_small_LOD2"]
    s2 = ["shrub_02_a_LOD1", "shrub_02_b_LOD1", "shrub_02_c_LOD1"]
    for x, z, k, s in (
        (-6.45, -6.75, 0, 0.85),
        (-6.4, -9.6, 2, 0.85),
        (-3.4, -9.95, 0, 0.95),
        (-0.2, -9.95, 2, 0.72),
        (2.25, -10.0, 0, 0.9),
        (5.5, -9.75, 2, 0.8),
        (6.45, -7.4, 0, 0.9),
        (6.45, -4.65, 0, 0.8),
        (-6.35, -4.35, 1, 0.9),
    ):
        plant("didelta_spinosa", dl[k], x, z, s)
    for x, z, s in (
        (-6.35, -7.35, 0.62),
        (-3.95, -9.75, 0.6),
        (0.75, -9.75, 0.62),
        (3.9, -9.6, 0.55),
        (6.35, -8.1, 0.6),
        (6.4, -5.3, 0.55),
    ):
        plant("searsia_burchellii", sb[0], x, z, s)
    for i, (x, z) in enumerate(
        (
            (-6.0, -5.75),
            (-6.05, -8.45),
            (-5.2, -9.45),
            (-0.75, -9.55),
            (1.95, -9.5),
            (3.4, -9.45),
            (5.95, -8.75),
            (6.0, -6.8),
            (6.0, -4.2),
            (-6.1, -3.95),
        )
    ):
        plant("shrub_02", s2[i % 3], x, z, R.uniform(0.45, 0.65))
    lp = "Medium_LOD2"
    for i in range(11):  # succulent ground cover spilling towards the edging
        t = R.random()
        x, z = (
            (L(-3.2 - 5.4 * t) - R.uniform(0.12, 0.42), -3.2 - 5.4 * t),
            (-5 + 10 * t, Bk(-5 + 10 * t) - R.uniform(0.12, 0.45)),
            (Rr(-3.2 - 5.4 * t) + R.uniform(0.12, 0.42), -3.2 - 5.4 * t),
        )[i % 3]
        plant("leipoldtia_schultzei", "leipoldtia_schultzei_" + lp, x, z, R.uniform(0.32, 0.6))
    gr = ["grass_medium_02_e", "grass_medium_02_d", "grass_medium_02_c"]
    for i in range(90):
        t = R.random()
        x, z = (
            (L(-3.1 - 5.6 * t) - R.uniform(0.08, 0.9), -3.1 - 5.6 * t),
            (-5.4 + 10.8 * t, Bk(-5.4 + 10.8 * t) - R.uniform(0.08, 0.9)),
            (Rr(-3.1 - 5.6 * t) + R.uniform(0.08, 0.9), -3.1 - 5.6 * t),
        )[i % 3]
        plant("grass_medium_02", gr[i % 3], max(-6.9, min(6.9, x)), max(-10.15, z), R.uniform(1.0, 2.6))
    # hose on the wing wall, tap, door mat, two planters against the stone
    append(
        "garden_hose_wall_mounted_01",
        (-4.95, 0.62, -0.37),
        math.pi / 2,
        1.0,
        g,
        name="dr_hose",
        only="garden_hose",
    )
    box("dr_end", (-5.76, -0.06, -0.2492), (-5.60, 3.415, -0.10), "render", g, bev=0)
    lathe("dr_tapb", [(0, 0), (0.018, 0), (0.018, 0.03), (0, 0.03)], (-4.62, 0.60, -0.27), "brushed", g, n=20)
    tube(
        "dr_tap",
        [(-4.62, 0.62, -0.25), (-4.62, 0.62, -0.33), (-4.62, 0.605, -0.345), (-4.62, 0.57, -0.348)],
        0.009,
        "brushed",
        g,
        n=14,
    )
    box("dr_taph", (-4.65, 0.655, -0.305), (-4.59, 0.662, -0.295), "brushed", g, bev=0.002)
    tube("dr_tapp", [(-4.62, -0.04, -0.262), (-4.62, 0.62, -0.262)], 0.009, "brushed", g, n=12)
    box(
        "dr_mat",
        (-2.55, -0.021, -0.78),
        (-1.65, -0.008, -0.30),
        "rug",
        g,
        bev=0.004,
        tint=(0.42, 0.36, 0.30),
        yaw=0.02,
    )
    for x, z, s, k in ((3.42, -0.62, 1.0, "a"),):
        lathe(
            "dr_pot",
            [
                (0, 0),
                (0.175, 0),
                (0.196, 0.006),
                (0.262, 0.40),
                (0.270, 0.425),
                (0.268, 0.436),
                (0.256, 0.437),
                (0.248, 0.42),
                (0.240, 0.375),
                (0, 0.37),
            ],
            (x, -0.02, z),
            "limestone",
            g,
            n=80,
            tint=(0.75, 0.72, 0.68),
        )
        plant("searsia_lucida", "searsia_lucida_e_LOD1", x, z, 1.15, y=0.355)
        plant("grass_medium_02", gr[0], x + 0.12, z + 0.05, 1.5, y=0.36)
        plant("grass_medium_02", gr[1], x - 0.12, z - 0.06, 1.4, y=0.36)
    for o in set(bpy.data.objects) - NEW:
        o[TAG] = 1


def main():
    bpy.ops.wm.open_mainfile(filepath=B + "env.blend")
    for n in ("interior", "exterior", "plants"):
        COL[n] = bpy.data.collections[n]
    for o in list(bpy.data.objects):
        if o.get(TAG) or o.name.startswith(("cutting1", "rug.", "rug")) and o.name != "rug_woven":
            bpy.data.objects.remove(o)
    sofa.swap()
    interior()
    exterior()
    twigs()
    bpy.ops.wm.save_as_mainfile(filepath=B + "env2.blend", compress=True)
    print("objects", len(bpy.data.objects))


if __name__ == "__main__":
    main()
