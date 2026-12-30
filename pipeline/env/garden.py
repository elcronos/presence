"""Garden: terrain, paving, fence, pergola, planting, lawn tiles and the olive tree."""

from house import *
from mathutils import kdtree, noise as mn


def lawnH(x, z):
    a = (
        0.0115 * math.sin(0.83 * x + 0.47 * z + 1.3)
        + 0.0085 * math.sin(-0.61 * x + 1.21 * z + 0.4)
        + 0.0055 * math.sin(2.17 * x + 1.33 * z + 2.1)
        + 0.0030 * math.sin(-3.1 * x + 3.7 * z + 5.2)
    )
    t = min(1, max(0, (-3 - z) / 0.35))
    return -0.05 + a * t * t * (3 - 2 * t)


BR = [
    ((-2.95, 2.05, -4.75), (-2.20, 1.45, -4.10)),
    ((-3.10, 2.15, -4.60), (-2.62, 1.66, -3.72)),
    ((-2.75, 2.20, -4.95), (-1.85, 1.72, -4.50)),
    ((-3.35, 2.20, -4.55), (-3.10, 1.70, -3.60)),
    ((-2.70, 2.10, -5.25), (-1.75, 1.60, -5.05)),
    ((-2.95, 2.35, -4.70), (-2.40, 1.98, -3.88)),
    ((-3.65, 2.15, -4.65), (-3.68, 1.74, -3.62)),
    ((-2.75, 2.25, -5.55), (-1.95, 1.88, -5.80)),
]
G = "exterior"


def bedf(x, z):  # planting bed mask: curved edges along both fences and the back
    w = 0.18 * math.sin(z * 0.9 + 0.5) + 0.08 * math.sin(z * 2.3)
    return (
        x < -5.75 + w
        or x > 5.45 + w * 1.3
        or z < -9.0 + 0.25 * math.sin(x * 0.7 + 1) + 0.1 * math.sin(x * 1.9)
    )


def ground():
    # limestone terrace, random ashlar in three sizes with open joints
    z = -0.262
    row = 0
    while z > -2.98:
        d = min(0.6, z + 3.0)
        x = -7.0 - R.random() * 0.5
        while x < 7.0:
            w = R.choice((0.6, 0.9, 0.9, 1.2))
            a, b = max(x, -7.0), min(x + w, 7.0)
            if b - a > 0.06:
                t = 0.90 + R.random() * 0.16
                box(
                    "paver",
                    (a + 0.002, -0.06, z - 0.002),
                    (b - 0.002, -0.02 + R.uniform(-0.0008, 0.0008), z - d + 0.002),
                    "limestone",
                    G,
                    bev=0.0035,
                    tint=(t, t * R.uniform(0.98, 1.01), t * R.uniform(0.94, 1.02)),
                    skip=("-y",),
                )
            x += w
        z -= d
        row += 1
    box("pave_bed", (-7, -0.08, -3.0), (7, -0.034, -0.25), "soil", G, bev=0)
    # steel edging between lawn and beds is implied by the soil lip
    n = 112
    m = 60
    lawn = grid(
        "lawn_ground",
        n,
        m,
        lambda u, v: (
            -7 + 14 * u,
            lawnH(-7 + 14 * u, -3.0 - 7.25 * v) - (0.012 if not bedf(-7 + 14 * u, -3 - 7.25 * v) else -0.018),
            -3.0 - 7.25 * v,
        ),
        lambda u, v: (14 * u, 7.25 * v),
        "lawn",
        G,
    )
    lawn.data.materials.append(MAT("soil"))
    for p in lawn.data.polygons:
        c = p.center
        if bedf(c.x, -c.y):
            p.material_index = 1
    for i in range(420):  # pebbles and fallen leaves in the beds
        x, z = R.uniform(-6.9, 6.9), R.uniform(-10.2, -3.05)
        if not bedf(x, z):
            continue
        s = R.uniform(0.008, 0.032) ** 1
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=2, radius=s)
        for v in bm.verts:
            v.co *= 1 + 0.25 * mn.noise(v.co / s * 1.1 + Vector((i, 0, 0)))
        bmesh.ops.scale(bm, vec=(1, R.uniform(0.6, 1), R.uniform(0.45, 0.7)), verts=bm.verts)
        bmesh.ops.rotate(bm, matrix=Matrix.Rotation(R.random() * 6, 3, "Z"), verts=bm.verts)
        bm.transform(Matrix.Translation(P(x, lawnH(x, z) + 0.02 + s * 0.25, z)))
        t = R.uniform(0.7, 1.25)
        boxuv(bm)
        finish("peb", bm, "pebble", G, True, (t, t * 0.98, t * 0.93), lm=False)


def walls():
    for s in (-1, 1):
        box("wing", (s * 5.70, -0.06, -0.249), (s * 7.0, 2.30, -0.02), "render", G, bev=0.006)
        box("wingcap", (s * 5.70, 2.30, -0.28), (s * 7.0, 2.33, 0.0), "alu_dark", G, bev=0.003)

    # weathered palings, posts behind
    def run(a, b):
        L = math.hypot(b[0] - a[0], b[1] - a[1])
        n = int(L / 0.102)
        dx, dz = (b[0] - a[0]) / L, (b[1] - a[1]) / L
        for i in range(n):
            s = (i + 0.5) * 0.102
            x, z = a[0] + dx * s, a[1] + dz * s
            t = R.uniform(0.62, 1.22)
            h = 1.9 + R.gauss(0, 0.006)
            w = 0.0503
            w2 = 0.009
            lo = (x - abs(dx) * w - abs(dz) * w2, -0.06, z - abs(dz) * w - abs(dx) * w2)
            hi = (x + abs(dx) * w + abs(dz) * w2, h, z + abs(dz) * w + abs(dx) * w2)
            u = R.randrange(12) * 0.133 + 0.012
            ob = box(
                "paling",
                lo,
                hi,
                "fence",
                G,
                bev=0.0025,
                seg=1,
                uvo=(u, R.random() * 1.6),
                jit=0.02,
                tint=(t, t * R.uniform(0.95, 1.02), t * R.uniform(0.88, 1.04)),
            )
            m = ob.data
            uvl = m.uv_layers.active.data  # keep each paling inside one scanned plank
            for p in m.polygons:
                for li in p.loop_indices:
                    co = m.vertices[m.loops[li].vertex_index].co
                    q = (co.x * dx - co.y * dz) - (x * dx + z * dz) if abs(p.normal.z) < 0.9 else 0
                    uvl[li].uv = (u + 0.060 + q * 1.15, co.z + uvl[li].uv[1] * 0 + (i * 0.37) % 1.6)

    run((-7.02, -0.25), (-7.02, -10.25))
    run((7.02, -0.25), (7.02, -10.25))
    run((-7.0, -10.27), (7.0, -10.27))
    for k in range(6):
        z = -0.4 - k * 1.95
        for s in (-1, 1):
            box("post", (s * 7.04, -0.1, z - 0.05), (s * 7.14, 1.86, z + 0.05), "fence", G, bev=0.004)
    # blade eave over the glazing: thin dark fascia, battened oak soffit, and the facade shadow it throws
    e0, e1, ez, ey = -3.75, 3.45, -1.10, 2.90
    box("eave", (e0, ey + 0.022, ez), (e1, ey + 0.13, -0.24), "render", G, bev=0.002)
    box("eave_f", (e0 - 0.006, ey, ez - 0.008), (e1 + 0.006, ey + 0.142, ez), "alu_dark", G, bev=0.002)
    for x in (e0 - 0.006, e1):
        box("eave_s", (x, ey, ez), (x + 0.006, ey + 0.142, -0.25), "alu_dark", G, bev=0.001)
    n = int((-0.26 - ez) / 0.075)
    for i in range(n):
        t = R.uniform(0.86, 1.1)
        z = ez + 0.012 + i * 0.075
        box(
            "soffit",
            (e0 + 0.004, ey, z),
            (e1 - 0.004, ey + 0.022, z + 0.062),
            "oak_cab",
            G,
            bev=0.0015,
            tint=(t, t, t),
        )
    # coursed limestone on the kitchen side, 30 mm proud of the render
    y = -0.06
    k = 0
    while y < 3.415:
        h = min((0.30, 0.20, 0.30, 0.40)[k % 4], 3.42 - y)
        x = 3.06 - R.random() * 0.4
        while x < 5.79:
            w = R.choice((0.45, 0.6, 0.75, 0.9))
            a, b = max(x, 3.06), min(x + w, 5.79)
            if b - a > 0.05:
                t = 0.84 + R.random() * 0.24
                box(
                    "clad",
                    (a + 0.0015, y + 0.0015, -0.282 + R.uniform(-0.002, 0.002)),
                    (b - 0.0015, y + h - 0.0015, -0.249),
                    "limestone",
                    G,
                    bev=0.003,
                    tint=(t, t * R.uniform(0.97, 1.01), t * R.uniform(0.92, 1.0)),
                    skip=("+z",),
                )
            x += w
        y += h
        k += 1
    # expression joints, downpipe and a wall light in the render
    for x in (-4.35,):
        box("joint", (x - 0.004, -0.05, -0.2512), (x + 0.004, 3.42, -0.2495), "dark_gap", G, bev=0)
    tube("downpipe", [(-5.62, -0.02, -0.30), (-5.62, 3.40, -0.30)], 0.038, "alu_dark", G, n=28)
    for y in (0.5, 1.7, 2.9):
        box("dp_br", (-5.665, y, -0.31), (-5.575, y + 0.018, -0.25), "alu_dark", G, bev=0.002)
    lathe(
        "wl",
        [(0, 0.0), (0.040, 0), (0.042, 0.002), (0.042, 0.158), (0.040, 0.16), (0, 0.16)],
        (-3.62, 1.86, -0.312),
        "alu_dark",
        G,
        n=40,
    )
    box("wl_b", (-3.645, 1.90, -0.29), (-3.595, 1.98, -0.25), "alu_dark", G, bev=0.002)
    # pergola over the outdoor seat
    x0, x1, z0, z1, h = 3.7, 6.7, -2.85, -0.30, 2.42
    for x in (x0, x1):
        box("pg_post", (x - 0.05, -0.02, z0), (x + 0.05, h, z0 + 0.10), "alu_dark", G, bev=0.003)
    for x in (x0, x1):
        box("pg_beam", (x - 0.025, h, z0), (x + 0.025, h + 0.14, z1 + 0.04), "alu_dark", G, bev=0.002)
    box("pg_f", (x0 - 0.025, h, z0), (x1 + 0.025, h + 0.14, z0 + 0.05), "alu_dark", G, bev=0.002)
    for i in range(27):
        t = R.uniform(0.85, 1.1)
        z = z0 + 0.09 + i * 0.094
        box(
            "slat",
            (x0 - 0.02, h + 0.141, z),
            (x1 + 0.02, h + 0.183, z + 0.042),
            "oak_cab",
            G,
            bev=0.002,
            tint=(t * 1.1, t * 1.05, t),
        )
    append("outdoor_table_chair_set_01", (5.25, -0.02, -1.55), 0.35, 1.0, G, name="outdoor_set")


VEGN = 0


def plant(id_, only, x, z, s, yaw=None, y=None):
    global VEGN
    VEGN += 1
    o = append(
        id_,
        (x, (lawnH(x, z) if y is None else y) - 0.01, z),
        R.random() * 6.28 if yaw is None else yaw,
        s,
        "plants",
        only=only,
        name=f"veg{VEGN}",
    )
    o["lm"] = False
    o["base_y"] = lawnH(x, z)
    return o


def planting():
    """Drifts of a few species, larger behind smaller, not an even scatter."""
    se = ["searsia_lucida_d_LOD1", "searsia_lucida_e_LOD1", "searsia_lucida_c_LOD2", "searsia_lucida_f_LOD1"]
    # overlapping groups of unequal age with open bed between them, tall at the back; (x, z, form, scale)
    for x, z, k, s in (
        (-6.55, -3.75, 0, 0.8),
        (-6.5, -5.0, 1, 1.75),
        (-6.62, -5.75, 0, 1.25),
        (-6.2, -5.45, 2, 0.7),
        (-6.5, -8.0, 1, 1.9),
        (-6.6, -8.75, 0, 1.45),
        (-6.1, -9.2, 3, 1.0),
        (-5.4, -9.85, 1, 1.7),
        (-4.75, -9.7, 2, 0.8),
        (-2.35, -9.95, 1, 1.85),
        (-1.75, -9.8, 0, 1.2),
        (-1.25, -9.65, 2, 0.62),
        (1.55, -9.9, 2, 0.75),
        (3.0, -9.95, 1, 1.55),
        (3.55, -9.85, 0, 1.5),
        (4.1, -9.98, 1, 1.95),
        (4.75, -9.7, 3, 0.9),
        (6.5, -9.3, 1, 1.7),
        (6.55, -8.55, 0, 1.1),
        (6.5, -6.2, 1, 1.8),
        (6.6, -5.55, 2, 0.95),
        (6.45, -3.7, 0, 0.7),
    ):
        plant("searsia_lucida", se[k], x, z, s)
    gr = ["grass_medium_02_e", "grass_medium_02_d", "grass_medium_02_c"]
    for cx, cz, n, sp in (
        (-6.1, -5.0, 11, 0.45),
        (-5.9, -7.3, 10, 0.42),
        (-2.4, -9.35, 12, 0.5),
        (0.4, -9.4, 13, 0.6),
        (6.0, -7.4, 12, 0.42),
        (5.95, -5.1, 11, 0.4),
        (5.7, -9.2, 9, 0.45),
        (-4.1, -9.3, 9, 0.45),
        (2.9, -9.35, 9, 0.5),
    ):
        for i in range(n):
            plant(
                "grass_medium_02",
                gr[(i * i + n) % 3],
                min(6.8, max(-6.8, cx + R.gauss(0, sp * 0.6))),
                max(-10.1, cz + R.gauss(0, sp)),
                R.uniform(1.7, 2.7),
            )
    for x, z, o, s in (
        (-5.95, -3.55, "Medium_LOD2", 0.62),
        (-6.05, -8.0, "Medium_LOD2", 0.6),
        (5.85, -3.6, "Medium_LOD2", 0.62),
        (2.8, -9.35, "Medium_LOD2", 0.6),
    ):
        plant("leipoldtia_schultzei", "leipoldtia_schultzei_" + o, x, z, s)
    rb = ["wild_rooibos_bush_c_LOD1", "wild_rooibos_bush_b_LOD2", "wild_rooibos_bush_d_LOD1"]
    for x, z in (
        (-6.0, -6.4),
        (-5.7, -8.75),
        (-1.6, -9.3),
        (1.3, -9.3),
        (4.0, -9.4),
        (6.05, -6.3),
        (5.9, -8.2),
        (-6.2, -4.4),
    ):
        for i in range(2):
            plant(
                "wild_rooibos_bush",
                rb[(i + int(z * 7)) % 3],
                x + R.gauss(0, 0.25),
                z + R.gauss(0, 0.2),
                R.uniform(1.1, 1.6),
            )


def turf_tile(t, r):
    """One 0.5 m tile: 3300 leading blades, then as many short ones filling in below, drawn only close to the viewer."""
    pal = np.array(
        [
            (0.080, 0.128, 0.028),
            (0.100, 0.148, 0.034),
            (0.064, 0.108, 0.026),
            (0.150, 0.158, 0.058),
            (0.27, 0.225, 0.115),
        ]
    )
    pr = [0.32, 0.28, 0.22, 0.11, 0.07]
    pr2 = [0.24, 0.18, 0.30, 0.12, 0.16]
    r2 = np.random.default_rng(100 + t)
    n = 3300
    V = []
    F = []
    C = []
    Wd = []
    for b in range(2 * n):
        g, low = (r, 1.0) if b < n else (r2, 0.62)
        x, y = g.random(2) * 0.5 - 0.25
        cl = mn.noise(Vector((x * 9 + t * 7, y * 9, 0)))
        h = low * max(0.010, (0.029 + 0.010 * cl) * g.lognormal(0, 0.34))
        w = g.uniform(0.0009, 0.0018)
        az = g.random() * 6.283
        bend = g.uniform(0.15, 1.5) * h
        d = np.array([math.cos(az), math.sin(az)])
        sd = np.array([-d[1], d[0]]) * w
        tw = g.uniform(-0.6, 0.6)
        k = len(V)
        c = pal[g.choice(5, p=pr if b < n else pr2)] * g.uniform(0.8, 1.25) * (1 if b < n else 0.8)
        for j, f in enumerate((0, 0.38, 0.72)):
            p = np.array([x, y]) + d * bend * f * f
            q = sd * (1 - 0.35 * f) * math.cos(tw * f)
            zz = h * f * (1 - 0.18 * f * bend / h)
            V += [(*(p - q), zz - 0.004 * (j == 0)), (*(p + q), zz - 0.004 * (j == 0))]
            C += [c * (0.42 + 0.58 * f)] * 2
            Wd += [f * low] * 2
        p = np.array([x, y]) + d * bend
        V.append((*p, h * (1 - 0.18 * bend / h)))
        C.append(c * 1.08)
        Wd.append(low)
        F += [(k, k + 1, k + 3, k + 2), (k + 2, k + 3, k + 5, k + 4), (k + 4, k + 5, k + 6)]
    me = bpy.data.meshes.new(f"turf{t}")
    me.from_pydata([tuple(map(float, v)) for v in V], [], F)
    a = me.color_attributes.new("tint", "FLOAT_COLOR", "POINT")
    a.data.foreach_set("color", np.c_[np.array(C), np.ones(len(V))].astype(np.float32).ravel())
    a = me.attributes.new("wind", "FLOAT_COLOR", "POINT")
    a.data.foreach_set("color", np.c_[np.array(Wd), np.zeros((len(V), 3))].astype(np.float32).ravel())
    for p in me.polygons:
        p.use_smooth = True
    return me


def lawn():
    """Six unique 0.5 m turf tiles. Blades are stored in random order so a prefix is a valid lower density."""
    r = np.random.default_rng(3)
    tiles = []
    for t in range(6):
        me = turf_tile(t, r)
        ob = bpy.data.objects.new(f"turf{t}", me)
        col("turf").objects.link(ob)
        me.materials.append(MAT("grass"))
        ob["lm"] = False
        ob["mat"] = "grass"
        ob.hide_render = True
        tiles.append(ob)
    inst = []
    for i in range(28):
        for j in range(15):
            x, z = -6.75 + i * 0.5, -3.25 - j * 0.5
            if z < -10:
                continue
            q = [bedf(x + a, z + b) for a in (-0.25, 0.25) for b in (-0.25, 0.25)]
            if all(q):
                continue
            k, a = r.integers(6), r.integers(4) * math.pi / 2
            inst.append((x, lawnH(x, z), z, float(a), int(k), int(any(q))))
            o = bpy.data.objects.new("ti", tiles[k].data)
            col("turf_inst").objects.link(o)
            o.matrix_world = Matrix.Translation(P(x, lawnH(x, z) - 0.012, z)) @ Matrix.Rotation(a, 4, "Z")
    json.dump(inst, open(B + "turf.json", "w"))


def weld_limbs(me, wl, limb):
    """Fuse the thick limbs into one continuous skin so branches grow out of the trunk, then re-map bark along each limb."""
    from scipy.spatial import cKDTree

    nv = len(me.vertices)
    co = np.empty(nv * 3, np.float32)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    own = np.full(nv, -1)
    keep = np.ones(nv, bool)  # thin vertices stay as swept tubes: the voxel grid cannot hold a 5 mm twig
    for i, (a, b, p, rs) in enumerate(limb):
        n = (b - a) // len(p)
        rr = np.repeat(np.array(rs), n)
        own[a:b] = np.where(rr > 0.0125, i, -1)
        keep[a:b] = rr <= 0.0145
    thin = np.where(keep)[0]

    def part(keep, name):
        bm = bmesh.new()
        bm.from_mesh(me)
        bm.verts.ensure_lookup_table()
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if keep[v.index] == 0], context="VERTS")
        m = bpy.data.meshes.new(name)
        return bm, m

    b1, m1 = part(own >= 0, "thick")
    bmesh.ops.holes_fill(b1, edges=b1.edges[:], sides=64)
    b1.to_mesh(m1)
    b1.free()
    o = bpy.data.objects.new("thick", m1)
    bpy.context.scene.collection.objects.link(o)
    r = o.modifiers.new("r", "REMESH")
    r.mode = "VOXEL"
    r.voxel_size = 0.0085
    k = o.modifiers.new("s", "SMOOTH")
    k.factor = 0.5
    k.iterations = 9
    dg = bpy.context.evaluated_depsgraph_get()
    m2 = bpy.data.meshes.new_from_object(o.evaluated_get(dg))
    bpy.data.objects.remove(o)
    n2 = len(m2.vertices)
    c2 = np.empty(n2 * 3, np.float32)
    m2.vertices.foreach_get("co", c2)
    c2 = c2.reshape(-1, 3)
    no = np.empty(n2 * 3, np.float32)
    m2.vertices.foreach_get("normal", no)
    no = no.reshape(-1, 3)
    # axis samples of every limb: point, frame, arc length
    A = []
    for i, (_, _, p, rs) in enumerate(limb):
        p = np.array(p)
        L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(p, axis=0), axis=1))]
        t = np.gradient(p, axis=0)
        t /= np.linalg.norm(t, axis=1, keepdims=True) + 1e-9
        n = np.cross(t[0], [0.3, 0.9, 0.1])
        n /= np.linalg.norm(n)
        for j in range(len(p)):
            n = n - t[j] * n.dot(t[j])
            n /= np.linalg.norm(n)
            A.append((*p[j], *t[j], *n, L[j], rs[j], i, max(1, round(2 * math.pi * rs[0] / 0.45)) * 0.9))
    A = np.array(A)
    T = cKDTree(A[:, :3])
    d, j = T.query(c2, k=12)
    sc = d - A[j, 10]
    best = j[np.arange(n2), sc.argmin(1)]
    f = np.empty(len(m2.loops), np.int32)
    m2.loops.foreach_get("vertex_index", f)
    q = f.reshape(-1, 4) if len(f) == 4 * len(m2.polygons) else None
    assert q is not None
    lim = A[best, 11].astype(int)[q]
    pick = lim[:, 0]  # one limb per face
    uv = np.zeros((len(q), 4, 2), np.float32)
    bk = uv.copy()
    trees = [(cKDTree(A[A[:, 11] == i][:, :3]), A[A[:, 11] == i]) for i in range(len(limb))]
    for i, (t, a) in enumerate(trees):
        s = np.where(pick == i)[0]
        if not len(s):
            continue
        X = c2[q[s].ravel()]
        _, jj = t.query(X)
        w = a[jj]
        r_ = X - w[:, :3]
        al = (r_ * w[:, 3:6]).sum(1)
        L = w[:, 9] + al
        r_ = r_ - w[:, 3:6] * al[:, None]
        bn = np.cross(w[:, 3:6], w[:, 6:9])
        an = np.arctan2((r_ * bn).sum(1), (r_ * w[:, 6:9]).sum(1)) / (2 * math.pi)
        an = an.reshape(-1, 4)
        an -= np.round(an - an[:, :1])
        uv[s, :, 0] = an * w[0, 12]
        uv[s, :, 1] = L.reshape(-1, 4)
        # bark keeps its true proportions: whole repeats round the limb, and the same scale along it (thin limbs at most 3x finer)
        C = 2 * math.pi * float(np.median(limb[i][3]))
        m_ = max(1, round(C / 0.9)) * 0.9
        bk[s, :, 0] = an * m_
        bk[s, :, 1] = L.reshape(-1, 4) * min(m_ / C, 3.0)
    # long fissures that follow the grain, sampled in limb space so they flow into the forks
    vu = np.zeros((n2, 2), np.float32)
    vu[q.ravel()] = uv.reshape(-1, 2)
    rad = A[best, 10]
    h = np.array(
        [
            1 - abs(mn.noise(Vector((u * 24 + 1.6 * mn.noise(Vector((u * 4, v * 3, 1))), v * 2.6, 3.1)))) * 2
            for u, v in vu
        ],
        np.float32,
    )
    h = np.clip(h, 0, 1) ** 3
    c2 = c2 - no * (h * np.clip(rad * 0.05, 0.0008, 0.0055))[:, None]
    m2.vertices.foreach_set("co", c2.astype(np.float32).ravel())
    m2.update()
    k = cKDTree(co[own >= 0])
    _, nn = k.query(c2)
    w2 = wl[own >= 0][nn]
    ul = m2.uv_layers.new(name=me.uv_layers[0].name)
    ul.data.foreach_set("uv", bk.reshape(-1, 2).ravel())
    b2, m3 = part(keep, "thin")
    m0 = thin
    b2.from_mesh(m2)
    out = bpy.data.meshes.new("olive_wood")
    b2.to_mesh(out)
    b2.free()
    print("welded limbs", len(limb), "verts", n2)
    # bmesh reuses freed slots, so vertex order is not thin-then-thick: match attributes by position
    fc = np.empty(len(out.vertices) * 3, np.float32)
    out.vertices.foreach_get("co", fc)
    dd, ii = cKDTree(np.r_[co[m0], c2]).query(fc.reshape(-1, 3))
    assert dd.max() < 1e-4, dd.max()
    return out, np.r_[wl[m0], w2][ii]


def olive():
    r = random.Random(41)
    kr = random.Random(77)
    base = Vector((-3.3, -0.05, -5.2))
    nodes = []
    par = []
    rad = []

    def add(p, q):
        nodes.append(Vector(p))
        par.append(q)
        return len(nodes) - 1

    # a short leaning, twisted bole that forks low, as old olives do
    k = add(base - Vector((0, 0.12, 0)), -1)
    p = base.copy()
    for i in range(1, 17):
        t = i / 16
        p = base + Vector((0.10 * math.sin(t * 2.6) + 0.05 * t, 1.02 * t, -0.05 * math.sin(t * 3.6)))
        k = add(p, k)
    fork = k
    ends = []
    for az, el, L in ((0.55, 0.95, 1.15), (2.5, 0.85, 1.05), (4.35, 1.05, 1.0), (5.6, 0.72, 0.85)):
        q = fork - (2 if az > 4 else 0)
        d = Vector((math.cos(az) * math.cos(el), math.sin(el), math.sin(az) * math.cos(el)))
        p = nodes[q].copy()
        m = int(L / 0.07)
        for i in range(m):
            d = (d + Vector((r.gauss(0, 0.16), r.gauss(0.03, 0.10), r.gauss(0, 0.16)))).normalized()
            p = p + d * 0.07
            q = add(p, q)
        ends.append(q)
    # attraction points in overlapping foliage lobes, open in the middle
    lob = [
        ((-3.2, 3.6, -5.1), 1.35),
        ((-2.3, 3.0, -4.5), 1.05),
        ((-4.3, 3.1, -5.6), 1.1),
        ((-3.0, 2.9, -6.3), 1.05),
        ((-3.9, 2.8, -4.2), 0.95),
        ((-2.2, 3.4, -5.7), 0.95),
        ((-3.5, 4.45, -5.2), 0.85),
        ((-4.5, 3.9, -4.9), 0.8),
        ((-2.0, 2.7, -5.0), 0.75),
        ((-4.6, 2.65, -4.7), 0.75),
        ((-3.6, 2.6, -6.4), 0.7),
        ((-3.0, 2.65, -4.0), 0.7),
    ]
    pts = []
    while len(pts) < 3000:
        c, R_ = r.choices(lob, [l[1] ** 3 for l in lob])[0]
        v = Vector((r.gauss(0, 1), r.gauss(0, 1), r.gauss(0, 1))).normalized() * R_ * (r.random() ** 0.45)
        v.y *= 0.78
        q = Vector(c) + v
        if q.y > 1.95:
            pts.append(q)
    alive = pts
    D = 0.075
    for it in range(120):
        kd = kdtree.KDTree(len(nodes))
        [kd.insert(n, i) for i, n in enumerate(nodes)]
        kd.balance()
        g = {}
        nxt = []
        for a in alive:
            c, i, d = kd.find(a)
            if d < 0.13:
                continue
            nxt.append(a)
            if d < 1.1 and i > 8:
                g.setdefault(i, Vector())
                g[i] += (a - c).normalized()
        alive = nxt
        if not g:
            break
        for i, v in g.items():
            back = (nodes[i] - nodes[par[i]]).normalized()
            d = (
                v.normalized()
                + back * 0.45
                + Vector((r.gauss(0, 0.22), r.gauss(0.02, 0.18), r.gauss(0, 0.22)))
            ).normalized()
            add(nodes[i] + d * D, i)
    touch = {}  # touchable branches, joined to the nearest limb
    kd = kdtree.KDTree(len(nodes))
    [kd.insert(n, i) for i, n in enumerate(nodes)]
    kd.balance()
    for b, (a, t) in enumerate(BR):
        a, t = Vector(a), Vector(t)
        c, i, d = kd.find(a)
        m = max(2, int(d / 0.08))
        q = i
        for s in range(1, m + 1):
            q = add(c.lerp(a, s / m) + Vector((0, 0.03 * math.sin(math.pi * s / m), 0)), q)
        for s in range(1, 13):
            u = s / 12
            q = add(a.lerp(t, u) + Vector((0, 0.13 * math.sin(math.pi * u) * (1 - 0.3 * u), 0)), q)
            touch[q] = (b, u)
    N = len(nodes)
    ch = [[] for _ in nodes]
    [ch[par[i]].append(i) for i in range(1, N)]
    w = [0.0] * N
    for i in range(N - 1, -1, -1):
        w[i] = (sum(w[c] ** 2.35 for c in ch[i])) ** (1 / 2.35) + 0.00004 if ch[i] else 0.0021
    k0 = 0.150 / w[8]
    rad = [max(0.0019, x * (k0 if x * k0 > 0.02 else 0.8 + (k0 - 0.8) * min(1, x * k0 / 0.02))) for x in w]
    for i in range(17):
        h = i / 16
        rad[i] = 0.150 + 0.085 * math.exp(-h * 6)
    flex = [0.0] * N
    for i in range(1, N):
        flex[i] = flex[par[i]] + (nodes[i] - nodes[par[i]]).length * min(1.0, 0.010 / rad[i]) * 0.35
    print("olive nodes", N, "max flex", round(max(flex), 2))
    # chains: follow the thickest child
    bm = bmesh.new()
    uv = bm.loops.layers.uv.verify()
    WL = []
    done = set()
    LIMB = []
    starts = [0]
    while starts:
        s = starts.pop()
        chain = [s] if s == 0 else [par[s], s]
        while ch[chain[-1]]:
            c = sorted(ch[chain[-1]], key=lambda c: -rad[c])
            starts += c[1:]
            chain.append(c[0])
        rs = [rad[i] for i in chain]
        if s == 0:  # taper through the fork over about half a metre instead of a step
            for _ in range(10):
                rs = (
                    rs[:1]
                    + [(rs[i - 1] + rs[i] * 2 + rs[i + 1]) / 4 for i in range(1, len(rs) - 1)]
                    + rs[-1:]
                )

        if s != 0:
            rs[0] = min(rs[0], rs[1] * 1.25)
        P_ = [P(*nodes[i]) for i in chain]
        # smooth the skeleton
        for _ in range(2):
            P_ = [P_[0]] + [(P_[i - 1] + P_[i] * 2 + P_[i + 1]) / 4 for i in range(1, len(P_) - 1)] + [P_[-1]]
        if rs[0] > 0.03 and len(P_) > 2:  # refine thick limbs
            q = []
            rr = []
            cc = []
            for i in range(len(P_) - 1):
                for t in (0, 0.5):
                    q.append(P_[i].lerp(P_[i + 1], t))
                    rr.append(rs[i] * (1 - t) + rs[i + 1] * t)
                    cc.append(chain[i])
            P_, rs, chain2 = q + [P_[-1]], rr + [rs[-1]], cc + [chain[-1]]
        else:
            chain2 = chain
        if (
            s != 0 and rs[0] > 0.012
        ):  # a limb swells where it leaves its parent: the collar, widest at the parent's surface and gone within two widths; knots along the way
            pr = rad[par[s]]
            r1 = rs[min(3, len(rs) - 1)]
            L_ = 0.0
            kn = [(kr.uniform(0.25, 2.2), kr.uniform(0.05, 0.16)) for _ in range(3)]
            for i in range(len(rs)):
                if i:
                    L_ += (P_[i] - P_[i - 1]).length
                rs[i] = min(
                    rs[i] * (1 + 0.24 * math.exp(-((max(0, L_ - pr * 0.9) / (1.5 * r1)) ** 2))),
                    max(rs[i], pr * 0.72),
                ) * (1 + sum(b * math.exp(-(((L_ - c) / (1.6 * r1)) ** 2)) for c, b in kn))
        v0 = len(bm.verts)
        T = (P_[1] - P_[0]).normalized()
        Nn = T.orthogonal().normalized()
        prev = None
        L = 0
        C0 = 2 * math.pi * max(rs[0], 0.01)
        for i, p in enumerate(P_):
            rr = rs[i]
            n = 40 if rs[0] > 0.09 else 18 if rs[0] > 0.03 else 8 if rs[0] > 0.008 else 4
            t = (P_[min(i + 1, len(P_) - 1)] - P_[max(i - 1, 0)]).normalized()
            Nn = (Nn - t * Nn.dot(t)).normalized()
            Bn = t.cross(Nn)
            ring = []
            if i:
                L += (p - P_[i - 1]).length
            for k in range(n):
                a = 2 * math.pi * k / n
                dirv = Nn * math.cos(a) + Bn * math.sin(a)
                e = 0
                if rs[0] > 0.03:  # fluted, spiralling muscle and burls
                    sp = a + L * 1.9
                    am = min(1, rr / 0.12)
                    e = (
                        am
                        * (
                            0.10 * math.sin(3 * sp + 0.6)
                            + 0.07 * math.sin(5 * sp - 1.1 + L * 2)
                            + 0.05 * math.sin(9 * sp + L * 5)
                        )
                        + 0.22 * am * mn.noise((p + dirv * rr) * 7)
                        + 0.10 * am * mn.noise((p + dirv * rr) * 21)
                    )
                    if s == 0 and L < 0.35:
                        e += (1 - L / 0.35) ** 2 * 0.28 * max(0, math.sin(4 * a + 0.5))
                v = bm.verts.new(p + dirv * rr * (1 + e))
                ring.append(v)
                u = touch.get(chain2[i])
                WL.append((flex[chain2[i]], 0, (u[0] + 1) / 8 if u else 0, u[1] if u else 0))
            if prev:
                for k in range(n):
                    f = bm.faces.new((prev[k], prev[(k + 1) % n], ring[(k + 1) % n], ring[k]))
                    rep = max(1, round(C0 / 0.45)) * 0.9 if rs[0] > 0.03 else C0
                    for l, (x, y) in zip(f.loops, ((k, L0), (k + 1, L0), (k + 1, L), (k, L))):
                        l[uv].uv = (x / n * rep, y)
            prev = ring
            L0 = L
        if rs[0] > 0.03:
            LIMB.append((v0, len(bm.verts), [tuple(p) for p in P_], list(rs)))
    me = bpy.data.meshes.new("olive_wood")
    bm.to_mesh(me)
    bm.free()
    me, WL = weld_limbs(me, np.array(WL, np.float32), LIMB)
    ob = finish_me("olive_wood", me, "bark", "olive", True, (1, 1, 1), lm=False)
    a = me.attributes.new("wind", "FLOAT_COLOR", "POINT")
    a.data.foreach_set("color", WL.ravel())
    # leafy shoots: opposite, decussate, narrow leaves
    V = []
    F = []
    C = []
    W = []
    Rn = np.random.default_rng(9)
    nl = 0
    tw = []

    def leaf(b, d, n, L, wd, fx, u):
        nonlocal nl
        nl += 1
        s = d.cross(n)
        s = s.normalized() if s.length > 1e-4 else d.orthogonal().normalized()
        n = s.cross(d).normalized()
        k = len(V)
        droop = r.uniform(-0.05, 0.22)
        fold = r.uniform(0.12, 0.35)
        old = r.random()
        c = (
            np.array((0.105, 0.125, 0.062))
            * r.uniform(0.75, 1.3)
            * np.array((r.uniform(0.9, 1.12), 1, r.uniform(0.8, 1.2)))
        )
        if old < 0.02:
            c = np.array((0.28, 0.20, 0.05))
        prof = (
            (
                (0, 0.10),
                (0.10, 0.42),
                (0.26, 0.82),
                (0.45, 1.0),
                (0.64, 0.90),
                (0.82, 0.56),
                (0.93, 0.24),
                (1, 0),
            )
            if u != (0, 0)
            else ((0, 0.10), (0.28, 0.86), (0.62, 0.92), (1, 0))
        )
        droop *= 1.8 if u != (0, 0) else 1
        for f_, ww in prof:
            q = b + d * (L * f_) - n * (droop * L * f_ * f_)
            if ww == 0:
                V.append(tuple(q))
                C.append(c)
                W.append((fx, 1.0, *u))
                continue
            for sg in (-1, 0, 1):
                V.append(tuple(q + s * (sg * wd * ww * 0.5) + n * (abs(sg) * fold * wd * 0.5 * ww)))
                C.append(c * (1.22 if sg == 0 else 1))
                W.append((fx, f_, *u))
        for a in range(0, 3 * (len(prof) - 2), 3):
            F.extend([(k + a, k + a + 1, k + a + 4, k + a + 3), (k + a + 1, k + a + 2, k + a + 5, k + a + 4)])
        e_ = k + 3 * (len(prof) - 2)
        F.extend([(e_, e_ + 1, e_ + 3), (e_ + 1, e_ + 2, e_ + 3)])

    def shoot(p, d, L, fx, u):
        n = max(3, int(L / 0.017))
        ph = r.random() * 3
        g = Vector((0, 0, -1))
        q = p.copy()
        pts = [q.copy()]
        for i in range(n):
            d = (d + g * 0.045 + Vector((r.gauss(0, 0.05), r.gauss(0, 0.05), r.gauss(0, 0.05)))).normalized()
            q = q + d * (L / n)
            pts.append(q.copy())
            f = (i + 1) / n
            if f < 0.08:
                continue
            a = ph + i * math.pi / 2
            N0 = d.orthogonal().normalized()
            N1 = d.cross(N0)
            for sg in (0, math.pi):
                if r.random() < 0.10:
                    continue
                o = N0 * math.cos(a + sg) + N1 * math.sin(a + sg)
                dd = (d * r.uniform(0.55, 0.95) + o * r.uniform(0.6, 1.0) + Vector((0, 0, 0.12))).normalized()
                up = (
                    Vector((0, 0, 1)) * 1.0 + o * 0.4 + Vector((r.gauss(0, 0.3), r.gauss(0, 0.3), 0))
                ).normalized()
                leaf(
                    q + o * 0.0012,
                    dd,
                    up,
                    r.uniform(0.038, 0.066) * (1 - 0.35 * f),
                    r.uniform(0.0085, 0.0135),
                    fx + L * f * 0.25,
                    u,
                )
        tw.append((pts, fx, u))

    for i in range(20, N):
        if rad[i] > 0.012:
            continue
        u = touch.get(i)
        d = (P(*nodes[i]) - P(*nodes[par[i]])).normalized()
        term = not ch[i]
        n = (3 if not u else 2) if term else (1 if u else (2 if r.random() < 0.45 else 1))
        for k in range(n):
            o = Vector((r.gauss(0, 1), r.gauss(0, 1), r.gauss(0, 1))).normalized()
            shoot(
                P(*nodes[i]),
                (d * (1.1 if term else 0.5) + o * 0.75).normalized(),
                r.uniform(0.10, 0.24) if not u else r.uniform(0.08, 0.16),
                flex[i],
                ((u[0] + 1) / 8, u[1]) if u else (0, 0),
            )
    print("olive leaves", nl)
    k0 = len(V)
    for pts_, fx, u in tw:  # shoot stems, three-sided
        T = (pts_[-1] - pts_[0]).normalized()
        a = T.orthogonal().normalized()
        b = T.cross(a)
        st = pts_[::3] + [pts_[-1]] if len(pts_) % 3 != 1 else pts_[::3]
        for i, p in enumerate(st):
            for k in range(3):
                an = k * 2.094
                V.append(tuple(p + (a * math.cos(an) + b * math.sin(an)) * (0.0013 - 0.0007 * i / len(st))))
                C.append(np.array((0.17, 0.165, 0.10)))
                W.append((fx, 0, *u))
            if i:
                m = len(V)
                for k in range(3):
                    F.append((m - 6 + k, m - 6 + (k + 1) % 3, m - 3 + (k + 1) % 3, m - 3 + k))
    me = bpy.data.meshes.new("olive_leaves")
    me.from_pydata(V, [], F)
    ob = bpy.data.objects.new("olive_leaves", me)
    col("olive").objects.link(ob)
    me.materials.append(MAT("leaf"))
    me.polygons.foreach_set("use_smooth", np.ones(len(F), bool))
    a = me.color_attributes.new("tint", "FLOAT_COLOR", "POINT")
    a.data.foreach_set("color", np.c_[np.array(C), np.ones(len(V))].astype(np.float32).ravel())
    a = me.attributes.new("wind", "FLOAT_COLOR", "POINT")
    a.data.foreach_set("color", np.array(W, np.float32).ravel())
    ob["lm"] = False
    ob["mat"] = "leaf"
    # fallen leaves under the tree
    V.clear()
    F.clear()
    C.clear()
    W.clear()
    for i in range(520):
        x, z = -3.3 + r.gauss(0, 1.7), -5.2 + r.gauss(0, 1.6)
        if abs(x) > 6.9 or z < -10 or z > -0.35:
            continue
        y = -0.018 if z > -3 else lawnH(x, z) + r.uniform(0.012, 0.030)
        a = r.random() * 6.28
        leaf(
            P(x, y, z),
            Vector((math.cos(a), math.sin(a), r.gauss(0, 0.12))).normalized(),
            Vector((r.gauss(0, 0.25), r.gauss(0, 0.25), 1)).normalized(),
            r.uniform(0.04, 0.062),
            0.012,
            0,
            (0, 0),
        )
        for j in range(10):
            C[-1 - j] = np.array((0.24, 0.18, 0.075)) * (0.6 + 0.8 * ((i * 37) % 100) / 100)
    me = bpy.data.meshes.new("fallen")
    me.from_pydata(V, [], F)
    ob = bpy.data.objects.new("fallen", me)
    col("olive").objects.link(ob)
    me.materials.append(MAT("leaf"))
    a = me.color_attributes.new("tint", "FLOAT_COLOR", "POINT")
    a.data.foreach_set("color", np.c_[np.array(C), np.ones(len(V))].astype(np.float32).ravel())
    a = me.attributes.new("wind", "FLOAT_COLOR", "POINT")
    a.data.foreach_set("color", np.zeros(len(V) * 4, np.float32))
    ob["lm"] = False
    ob["mat"] = "leaf"


def distant():
    """Neighbouring trees beyond the fence: static, matte, never closer than 4 m. Candidates for the splat layer."""
    src = append("jacaranda_tree", (0, -60, 0), 0, 1, "distant", only="jacaranda_tree_LOD1", name="dist_src")
    src["lm"] = False
    me = src.data
    me.transform(Matrix.Translation(-P(0, -60, 0)))
    for i, (x, z, s, a) in enumerate(
        (
            (-9.5, -17, 0.42, 0.3),
            (-1.5, -20, 0.50, 2.0),
            (7.5, -17.5, 0.40, 4.1),
            (14, -13, 0.45, 1.1),
            (-15, -11, 0.46, 5.0),
            (2.8, -15.5, 0.26, 3.3),
            (-5.5, -15.2, 0.25, 0.9),
        )
    ):
        o = bpy.data.objects.new(f"dist{i}", me)
        col("distant").objects.link(o)
        o.matrix_world = Matrix.Translation(P(x, -0.4, z)) @ Matrix.Rotation(a, 4, "Z") @ Matrix.Scale(s, 4)
        o["lm"] = False
    bpy.data.objects.remove(src)


if __name__ == "__main__":
    import time

    bpy.ops.wm.open_mainfile(filepath=B + "house.blend")
    for c in bpy.data.collections:
        COL[c.name] = c
    for f in (ground, walls, planting, lawn, olive, distant):
        t = time.time()
        f()
        print(f.__name__, round(time.time() - t, 1), "s", flush=True)
    bpy.ops.wm.save_as_mainfile(filepath=B + "env.blend", compress=False)
