"""Architecture, kitchen and furniture. Dimensions follow docs/SPEC.md."""

import os

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
import math, os, json
from geo import *

B = ROOT + "/build/"


def append(id_, at, yaw=0, scale=1, group="interior", pick=None, name=None, norm=None, only=None):
    """Append a Poly Haven model, join its meshes, stand it on the floor at runtime position."""
    p = B + f"models/{id_}/{id_}.blend"
    with bpy.data.libraries.load(p) as (s, d):
        d.objects = s.objects
    obs = [o for o in d.objects if o and o.type == "MESH" and "LOD" not in o.name.upper().replace("LOD0", "")]
    if only:
        obs = [o for o in d.objects if o and o.name.split(".")[0] == only][:1]
    if pick is not None:
        obs = [obs[i] for i in pick]
    out = []
    for o in obs:
        col(group).objects.link(o)
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    bm = bmesh.new()
    mats = []
    for o in obs:
        me = bpy.data.meshes.new_from_object(o.evaluated_get(dg))
        me.transform(o.matrix_world)
        base = []
        for m in me.materials:
            if m not in mats:
                mats.append(m)
            base.append(mats.index(m))
        for q in me.polygons:
            q.material_index = base[q.material_index] if base else 0
        bm.from_mesh(me)
    for o in d.objects:
        if o:
            bpy.data.objects.remove(o)
    me = bpy.data.meshes.new(name or id_)
    xs = [v.co for v in bm.verts]
    lo = Vector([min(c[i] for c in xs) for i in range(3)])
    hi = Vector([max(c[i] for c in xs) for i in range(3)])
    c = (lo + hi) / 2
    k = scale if norm is None else norm / (hi.z - lo.z)
    bm.transform(
        Matrix.Translation(P(*at))
        @ Matrix.Rotation(yaw, 4, "Z")
        @ Matrix.Scale(k, 4)
        @ Matrix.Translation((-c.x, -c.y, -lo.z))
    )
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name or id_, me)
    col(group).objects.link(ob)
    for m in mats:
        me.materials.append(m)
    a = me.color_attributes.new("tint", "FLOAT_COLOR", "CORNER")
    a.data.foreach_set("color", np.ones(len(me.loops) * 4, np.float32))
    ob["lm"] = True
    ob["mat"] = "ph:" + id_
    return ob


def shell():
    # oak boards, individually cut, with sub-millimetre gaps
    w = 0.19
    x = -5.5
    i = 0
    while x < 5.5 - 1e-6:
        x1 = min(x + w, 5.5)
        z = -R.random() * 1.6
        while z < 7:
            L = 1.5 + R.random() * 0.9
            a = max(z, 0.0)
            b = min(z + L, 7.0)
            if b - a > 0.02:
                t = 0.84 + R.random() * 0.26
                ox = R.random()
                box(
                    f"board{i}",
                    (x + 0.0004, -0.02, a + 0.0005),
                    (x1 - 0.0004, R.uniform(-0.0003, 0.0002), b - 0.0005),
                    "oak_floor",
                    bev=0.0016,
                    seg=1,
                    rot=math.pi / 2,
                    tint=(t, t * R.uniform(0.975, 1.01), t * R.uniform(0.93, 1.02)),
                    skip=("-y",),
                )
                i += 1
            z += L
        x += w
    box("subfloor", (-5.6, -0.06, -0.02), (5.6, -0.021, 7.1), "dark_gap", bev=0)
    H = 2.9
    W = 0.25
    box("wall_l", (-5.75, 0, -0.25), (-5.5, H + 0.1, 7.25), "plaster", bev=0)
    box("wall_r", (5.5, 0, -0.25), (5.75, H + 0.1, 7.25), "plaster", bev=0)
    box("wall_b", (-5.5, 0, 7), (5.5, H + 0.1, 7.25), "plaster", bev=0)
    # facade: plaster lining inside, render outside, rounded reveals
    for s, (a, b) in (("l", (-5.5, -3.0)), ("r", (3.0, 5.5))):
        box("fac_in_" + s, (a, 0, -0.125), (b, H + 0.1, 0), "plaster", bev=0.004)
        box(
            "fac_out_" + s,
            (a - 0.25 if s == "l" else a, -0.06, -0.25),
            (b + (0.25 if s == "r" else 0), 3.42, -0.1251),
            "render",
            "exterior",
            bev=0,
            uvo=(0, 0),
        )
    box("lintel_in", (-3.0, 2.70, -0.125), (3.0, H + 0.1, 0), "plaster", bev=0.004)
    box("lintel_out", (-3.0, 2.70, -0.25), (3.0, 3.42, -0.1251), "render", "exterior", bev=0, uvo=(0, 0))
    box("capping", (-5.80, 3.42, -0.29), (5.80, 3.45, 7.3), "alu_dark", "exterior", bev=0.003)
    box("side_l", (-5.76, -0.06, -0.1), (-5.751, 3.42, 7.26), "render", "exterior", bev=0)
    box("side_r", (5.751, -0.06, -0.1), (5.76, 3.42, 7.26), "render", "exterior", bev=0)
    # ceiling with a recessed curtain pelmet and a shadow gap at the walls
    box("ceiling", (-5.485, H, 0.24), (5.485, H + 0.05, 6.985), "ceiling", bev=0.0015)
    box("pelmet_top", (-5.8, H + 0.06, -0.2), (5.8, H + 0.12, 7.3), "ceiling", bev=0)
    for a, b in (((-5.5, H, 0), (-5.45, H + 0.06, 7)), ((5.45, H, 0), (5.5, H + 0.06, 7))):
        pass
    # skirting
    for n, a, b in (
        ("l", (-5.5, 0, 0), (-5.485, 0.09, 7)),
        ("b1", (-5.5, 0, 6.985), (-4.66, 0.09, 7)),
        ("b2", (-3.74, 0, 6.985), (1.2, 0.09, 7)),
        ("r", (5.485, 0, 0), (5.5, 0.09, 6.4)),
        ("f1", (-5.5, 0, 0), (-3.0, 0.09, 0.015)),
        ("f2", (3.0, 0, 0), (5.5, 0.09, 0.015)),
    ):
        box("skirt_" + n, a, b, "paint_white", bev=0.002)
    # full-height flush door in a 6 mm shadow gap
    box("door_gap", (-4.658, 0, 6.994), (-3.742, 2.872, 7.0), "dark_gap", bev=0)
    box("door_leaf", (-4.652, 0.006, 6.966), (-3.748, 2.866, 7.0), "oak_cab", bev=0.0015, rot=math.pi / 2)
    tube(
        "lever",
        [(-3.86, 1.02, 6.965), (-3.86, 1.02, 6.915), (-3.875, 1.02, 6.905), (-3.98, 1.02, 6.905)],
        0.009,
        "brushed",
    )
    lathe("rose", [(0, 0), (0.026, 0), (0.026, 0.002), (0, 0.002)], (0, 0, 0), "brushed").matrix_world = (
        Matrix.Translation(P(-3.86, 1.02, 6.963)) @ Matrix.Rotation(math.pi / 2, 4, "X")
    )
    # Australian light switch and power point
    box("switch", (-3.52, 1.02, 6.991), (-3.45, 1.136, 7), "plastic_white", bev=0.003)
    box("rocker", (-3.497, 1.06, 6.988), (-3.473, 1.096, 6.992), "plastic_white", bev=0.001)
    box("gpo", (-5.5, 0.24, 5.86), (-5.491, 0.31, 5.976), "plastic_white", bev=0.003)
    for z in (5.892, 5.944):
        for dy, dz, r in ((0.008, -0.008, 0.5), (0.008, 0.008, -0.5), (-0.012, 0, 0)):
            box(
                "slot",
                (-5.4925, 0.268 + dy - 0.004, z + dz - 0.0008),
                (-5.4905, 0.268 + dy + 0.004, z + dz + 0.0008),
                "dark_gap",
                bev=0,
            )
    # recessed downlights (off), slot diffuser, smoke alarm
    for x in (-4.2, -1.9, 0.4):
        for z in (1.5, 3.6, 5.7):
            lathe(
                "dl",
                [
                    (0.0365, 0.001),
                    (0.0372, -0.0035),
                    (0.0400, -0.0052),
                    (0.0462, -0.0048),
                    (0.0482, -0.0028),
                    (0.0486, 0.001),
                ],
                (x, H, z),
                "plastic_white",
                n=48,
            )
            lathe("dl_in", [(0, -0.0012), (0.0368, -0.0012)], (x, H, z), "dark_gap", n=32)
    for k in range(3):
        box(
            "slot_ac",
            (-3.2, H - 0.003, 6.42 + k * 0.026),
            (-0.6, H + 0.001, 6.438 + k * 0.026),
            "dark_gap",
            bev=0,
        )
    lathe(
        "smoke",
        [(0, -0.036), (0.034, -0.036), (0.05, -0.030), (0.056, -0.010), (0.056, 0)],
        (-2.6, H, 5.3),
        "plastic_white",
    )
    # curtain track in the pelmet
    box("track", (-3.85, 2.675, 0.085), (3.85, 2.69, 0.125), "plastic_white", bev=0.002)
    for x in (-3.8, -1.9, 0, 1.9, 3.8):
        box("trk_br", (x - 0.008, 2.69, 0.09), (x + 0.008, 2.96, 0.12), "plastic_white", bev=0.001)


def sliding_door():
    g = "interior"
    Y0, Y1 = 0.012, 2.70
    f = 0.05
    # frame, sill with two rails, drainage slot
    box("jamb_l", (-3.04, 0, -0.215), (-2.985, 2.72, -0.03), "alu_dark", g, bev=0.0015)
    box("jamb_r", (2.985, 0, -0.215), (3.0, 2.72, -0.03), "alu_dark", g, bev=0.0015)
    box("head", (-3.0, 2.685, -0.215), (3.0, 2.70, -0.03), "alu_dark", g, bev=0.0015)
    box("sill", (-3.0, -0.03, -0.25), (3.0, 0.004, 0), "alu_dark", g, bev=0.0015)
    for z in (-0.08, -0.16):
        for d in (-0.012, 0.012):
            box(
                "rail", (-3.0, 0.004, z + d - 0.0015), (3.0, 0.012, z + d + 0.0015), "alu_dark", g, bev=0.0008
            )

    def panel(x0, x1, z, group):
        q = []
        t = 0.0275
        q += [
            box("p_sl", (x0, Y0, z - t), (x0 + f, Y1 - 0.012, z + t), "alu_dark", group, bev=0.0015),
            box("p_sr", (x1 - f, Y0, z - t), (x1, Y1 - 0.012, z + t), "alu_dark", group, bev=0.0015),
        ]
        q += [
            box("p_b", (x0 + f, Y0, z - t), (x1 - f, Y0 + 0.07, z + t), "alu_dark", group, bev=0.0015),
            box(
                "p_t", (x0 + f, Y1 - 0.062, z - t), (x1 - f, Y1 - 0.012, z + t), "alu_dark", group, bev=0.0015
            ),
        ]
        for a, b in (
            ((x0 + f, Y0 + 0.07, z - 0.016), (x0 + f + 0.006, Y1 - 0.062, z + 0.016)),
            ((x1 - f - 0.006, Y0 + 0.07, z - 0.016), (x1 - f, Y1 - 0.062, z + 0.016)),
            ((x0 + f, Y0 + 0.07, z - 0.016), (x1 - f, Y0 + 0.076, z + 0.016)),
            ((x0 + f, Y1 - 0.068, z - 0.016), (x1 - f, Y1 - 0.062, z + 0.016)),
        ):
            q.append(box("gasket", a, b, "rubber", group, bev=0.001))
        return q

    panel(0, 3.0, -0.16, g)
    panel(-3.05, 0, -0.08, "door")
    # D pull, grip bar centre at SPEC position
    x, z, r = -2.97, -0.02, 0.011
    pts = (
        [(x, 0.90, -0.055), (x, 0.90, -0.034)]
        + [(x, 0.90 + 0.014 * (1 - math.cos(a)), -0.034 + 0.014 * math.sin(a)) for a in (0.4, 0.8, 1.2, 1.57)]
        + [(x, y, z) for y in (0.98, 1.05, 1.12)]
        + [(x, 1.20 - 0.014 * (1 - math.cos(a)), -0.034 + 0.014 * math.sin(a)) for a in (1.57, 1.2, 0.8, 0.4)]
        + [(x, 1.20, -0.034), (x, 1.20, -0.055)]
    )
    tube("handle", pts, r, "brushed", "door", n=20)
    for y in (0.90, 1.20):
        box(
            "plate",
            (x - 0.016, y - 0.022, -0.0545),
            (x + 0.016, y + 0.022, -0.050),
            "brushed",
            "door",
            bev=0.0015,
        )
    for n, x0, x1, z, gr in (
        ("glass_fixed", 0.05, 2.95, -0.16, "glass_fixed"),
        ("glass_slide", -3.0, -0.05, -0.08, "glass_door"),
    ):
        box(n, (x0, Y0 + 0.07, z - 0.012), (x1, Y1 - 0.062, z + 0.012), "glass", gr, bev=0)["lm"] = False


def kitchen():
    g = "interior"
    X0, X1 = 1.2, 5.5
    zf = 6.4
    box("kick", (X0 + 0.02, 0, zf + 0.05), (X1, 0.1, 7), "dark_gap", g, bev=0)
    w = (X1 - X0) / 7
    gap = 0.0016

    def front(a, b, m="oak_cab", **k):
        return box("front", a, b, m, g, bev=0.0012, rot=math.pi / 2, **k)

    box("end_panel", (X0, 0, zf), (X0 + 0.02, H_CAB, 7), "oak_cab", g, bev=0.0012, rot=math.pi / 2)
    u0 = 0.37  # texture continues across fronts, as in sequence-matched veneer
    for i in range(7):
        a = X0 + 0.02 + i * (X1 - X0 - 0.02) / 7
        b = a + (X1 - X0 - 0.02) / 7
        nicheL = 2 <= i <= 5
        box("carc", (a, 0.1, zf + 0.022), (b, H_CAB, 7), "dark_gap", g, bev=0) if not nicheL else None
        U = dict(uvo=(u0, R.random() * 0.02))
        if not nicheL:
            if i == 1:  # oven tower
                front((a + gap, 0.1, zf), (b - gap, 0.62, zf + 0.02), **U)
                box(
                    "oven",
                    (a + gap, 0.625, zf - 0.002),
                    (b - gap, 1.215, zf + 0.02),
                    "black_glass",
                    g,
                    bev=0.002,
                )
                tube(
                    "oven_h",
                    [
                        (a + 0.06, 1.15, zf - 0.002),
                        (a + 0.06, 1.15, zf - 0.04),
                        (b - 0.06, 1.15, zf - 0.04),
                        (b - 0.06, 1.15, zf - 0.002),
                    ],
                    0.006,
                    "brushed",
                    g,
                    n=12,
                )
                box(
                    "micro",
                    (a + gap, 1.22, zf - 0.002),
                    (b - gap, 1.60, zf + 0.02),
                    "black_glass",
                    g,
                    bev=0.002,
                )
                front((a + gap, 1.605, zf), (b - gap, H_CAB, zf + 0.02), **U)
            else:
                front((a + gap, 0.1, zf), (b - gap, H_CAB, zf + 0.02), **U)
        else:
            box("carcL", (a, 0.1, zf + 0.022), (b, 0.86, 7), "dark_gap", g, bev=0)
            box("carcU", (a, 1.62, zf + 0.27), (b, H_CAB, 7), "dark_gap", g, bev=0)
            front((a + gap, 0.1, zf), (b - gap, 0.475, zf + 0.02), **U)
            front((a + gap, 0.479, zf), (b - gap, 0.842, zf + 0.02), **U)
            front((a + gap, 1.60, zf + 0.25), (b - gap, H_CAB, zf + 0.27), **U)
    a = X0 + 0.02 + 2 * (X1 - X0 - 0.02) / 7
    b = X0 + 0.02 + 6 * (X1 - X0 - 0.02) / 7
    box("bench", (a, 0.86, zf - 0.012), (b, 0.90, 7), "travertine", g, bev=0.002)
    box("splash", (a, 0.90, 6.975), (b, 1.60, 7), "travertine", g, bev=0)
    box("under", (a, 1.60, zf + 0.25), (b, 1.62, 7), "oak_cab", g, bev=0.001)
    box("filler", (X0, H_CAB, zf), (X1, 2.9, 7), "plaster", g, bev=0.002)
    box("cooktop", (3.15, 0.900, 6.52), (3.95, 0.906, 6.93), "black_glass", g, bev=0.002)
    for x in (2.75, 3.6, 4.35):
        lathe("undercab", [(0, 0), (0.028, 0), (0.03, 0.003)], (x, 1.597, 6.8), "plastic_white", g, n=24)
    # waterfall island: mitred 40 mm slabs, vein turning down the ends
    x0, x1, z0, z1 = 2.0, 4.6, 4.125, 5.075
    t = 0.04
    box("isl_top", (x0, 0.92 - t, z0), (x1, 0.92, z1), "travertine", g, bev=0.0025, uvo=(0.1, 0.2))
    box("isl_l", (x0, 0, z0), (x0 + t, 0.92 - t - 0.0006, z1), "travertine", g, bev=0.0025, uvo=(0.4, 0.3))
    box("isl_r", (x1 - t, 0, z0), (x1, 0.92 - t - 0.0006, z1), "travertine", g, bev=0.0025, uvo=(0.9, 0.6))
    box(
        "isl_core",
        (x0 + t, 0.08, z0 + 0.30),
        (x1 - t, 0.92 - t, z1 - 0.02),
        "oak_cab",
        g,
        bev=0.001,
        rot=math.pi / 2,
    )
    box("isl_kick", (x0 + t, 0, z0 + 0.34), (x1 - t, 0.08, z1 - 0.06), "dark_gap", g, bev=0)
    for i in range(4):
        a = x0 + t + i * (x1 - x0 - 2 * t) / 4
        front((a + gap, 0.08, z1 - 0.02), (a + (x1 - x0 - 2 * t) / 4 - gap, 0.866, z1))
    # sink and gooseneck mixer
    for a, b in (
        ((3.0, 0.72, 4.50), (3.72, 0.725, 4.92)),
        ((3.0, 0.72, 4.50), (3.004, 0.9205, 4.92)),
        ((3.716, 0.72, 4.50), (3.72, 0.9205, 4.92)),
        ((3.0, 0.72, 4.50), (3.72, 0.9205, 4.504)),
        ((3.0, 0.72, 4.916), (3.72, 0.9205, 4.92)),
    ):
        box("sink", a, b, "brushed", g, bev=0.001)
    x, z = 3.36, 4.975
    lathe(
        "tap_base",
        [(0, 0), (0.026, 0), (0.026, 0.004), (0.017, 0.006), (0.017, 0.05), (0.013, 0.053)],
        (x, 0.92, z),
        "brushed",
        g,
        n=32,
    )
    tube(
        "tap",
        [(x, 0.96, z), (x, 1.22, z)]
        + [
            (x, 1.22 + 0.10 * math.sin(a), z - 0.10 + 0.10 * math.cos(a))
            for a in [i * math.pi / 14 for i in range(1, 15)]
        ]
        + [(x, 1.17, z - 0.20)],
        0.0115,
        "brushed",
        g,
        n=20,
    )
    tube(
        "tap_lv",
        [(x + 0.012, 0.955, z), (x + 0.05, 0.958, z), (x + 0.10, 0.972, z)],
        0.0045,
        "brushed",
        g,
        n=12,
    )
    for i, (x, z) in enumerate(((2.52, 3.97), (3.27, 4.02), (4.06, 3.93))):
        stool(i, x, z, 0.31 * i)
    append("wooden_bowl_01", (2.52, 0.92, 4.72), 0.4, 0.95)
    for k, (x, y, z) in enumerate(
        ((2.47, 0.945, 4.70), (2.56, 0.945, 4.68), (2.54, 0.946, 4.78), (2.52, 0.985, 4.72))
    ):
        prof = [
            (
                max(0, 0.030 * math.sin(a) ** 0.8 * (1)),
                -0.038 * math.cos(a) * (1.1 if abs(math.cos(a)) > 0.93 else 1),
            )
            for a in [i * math.pi / 14 for i in range(15)]
        ]
        o = lathe(f"lemon{k}", prof, (0, 0, 0), "lemon", g, n=24, tint=(1, 0.93 + 0.05 * k, 1))
        o.matrix_world = (
            Matrix.Translation(P(x, y + 0.01, z))
            @ Matrix.Rotation(1.2 + k * 0.7, 4, "X")
            @ Matrix.Rotation(k * 1.3, 4, "Z")
        )
    append("ceramic_vase_02", (5.02, 0.90, 6.78), 0.3, 0.8) if False else None
    append("ceramic_vase_02", (2.68, 0.90, 6.80), 0.3, 0.85)
    for i, (w_, h_) in enumerate(((0.30, 0.42), (0.24, 0.34))):
        o = box(
            f"cutting{i}",
            (-w_ / 2, 0, -0.010),
            (w_ / 2, h_, 0.010),
            ("oak_cab", "walnut")[i],
            g,
            bev=0.006,
            seg=3,
            rot=math.pi / 2,
        )
        o.matrix_world = Matrix.Translation(P(4.38 + 0.09 * i, 0.902, 6.935 - 0.03 * i)) @ Matrix.Rotation(
            -0.13, 4, "X"
        )
    for i, z in enumerate((4.3, 4.9)):  # slim pendants
        pass
    for x in (2.75, 3.85):
        lathe(
            "pend",
            [
                (0.011, 0.24),
                (0.030, 0.235),
                (0.034, 0.225),
                (0.036, 0.01),
                (0.034, 0),
                (0.031, 0.004),
                (0.031, 0.20),
                (0, 0.205),
            ],
            (x, 1.78, 4.58),
            "ceramic_dark",
            g,
            n=40,
        )
        tube("cord", [(x, 2.02, 4.58), (x, 2.9, 4.58)], 0.0022, "rubber", g, n=8)
        lathe(
            "canopy",
            [(0, -0.018), (0.045, -0.018), (0.048, -0.014), (0.048, 0)],
            (x, 2.9, 4.58),
            "ceramic_dark",
            g,
        )


H_CAB = 2.56


def stool(i, x, z, yaw):
    """Counter stool: blackened steel rod frame, dished oak seat with a stitched leather pad."""
    g = "interior"
    H = 0.655
    lathe(
        f"stool_seat{i}",
        [
            (0, -0.030),
            (0.150, -0.030),
            (0.172, -0.022),
            (0.178, -0.012),
            (0.178, -0.004),
            (0.172, 0),
            (0.160, 0.001),
            (0, -0.002),
        ],
        (x, H, z),
        "oak_cab",
        g,
        n=64,
    )
    lathe(
        f"stool_pad{i}",
        [
            (0, 0.0145),
            (0.09, 0.0150),
            (0.140, 0.0165),
            (0.152, 0.0150),
            (0.1575, 0.0085),
            (0.1575, 0.003),
            (0.154, 0),
        ],
        (x, H, z),
        "leather",
        g,
        n=64,
    )
    for k in range(4):
        a = yaw + math.pi / 4 + k * math.pi / 2
        c, t = math.cos(a), math.sin(a)
        tube(
            f"stool_leg{i}",
            [
                (x + c * q, y, z + t * q)
                for q, y in (
                    (0.215, 0.002),
                    (0.197, 0.22),
                    (0.168, 0.56),
                    (0.150, 0.622),
                    (0.120, 0.627),
                    (0.02, 0.627),
                )
            ],
            0.0075,
            "steel_black",
            g,
            n=14,
        )
    R_ = 0.198
    tube(
        f"stool_ring{i}",
        [
            (x + R_ * math.cos(q), 0.215, z + R_ * math.sin(q))
            for q in [k * 2 * math.pi / 48 for k in range(49)]
        ],
        0.0065,
        "steel_black",
        g,
        n=12,
        caps=False,
    )


def cushion(
    name,
    c,
    s,
    mat,
    press,
    seed,
    tilt=(0, 0, 0),
    group="interior",
    floor=None,
    crown=1,
    frames=26,
    stiff=22,
    sub=26,
):
    """Sewn cushion: a box of cloth inflated by filling pressure, seams gathered, then settled."""
    rr = random.Random(seed)
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=1, y_segments=1, size=0.5)
    bm.free()
    nx, ny = sub, max(8, int(sub * s[2] / s[0]))
    nz = 5
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1)
    bm2 = bmesh.new()
    import itertools

    V = {}

    def vt(i, j, k):
        if (i, j, k) not in V:
            V[i, j, k] = bm2.verts.new(((i / nx - 0.5) * s[0], (j / ny - 0.5) * s[2], (k / nz - 0.5) * s[1]))
        return V[i, j, k]

    for i, j in itertools.product(range(nx), range(ny)):
        bm2.faces.new((vt(i, j, nz), vt(i + 1, j, nz), vt(i + 1, j + 1, nz), vt(i, j + 1, nz)))
        bm2.faces.new((vt(i, j + 1, 0), vt(i + 1, j + 1, 0), vt(i + 1, j, 0), vt(i, j, 0)))
    for i, k in itertools.product(range(nx), range(nz)):
        bm2.faces.new((vt(i, 0, k), vt(i + 1, 0, k), vt(i + 1, 0, k + 1), vt(i, 0, k + 1)))
        bm2.faces.new((vt(i, ny, k + 1), vt(i + 1, ny, k + 1), vt(i + 1, ny, k), vt(i, ny, k)))
    for j, k in itertools.product(range(ny), range(nz)):
        bm2.faces.new((vt(0, j, k + 1), vt(0, j + 1, k + 1), vt(0, j + 1, k), vt(0, j, k)))
        bm2.faces.new((vt(nx, j, k), vt(nx, j + 1, k), vt(nx, j + 1, k + 1), vt(nx, j, k + 1)))
    ring = (
        [(i, 0, nz) for i in range(nx)]
        + [(nx, j, nz) for j in range(ny)]
        + [(i, ny, nz) for i in range(nx, 0, -1)]
        + [(0, j, nz) for j in range(ny, 0, -1)]
    )
    bm2.verts.index_update()
    ring = [V[k].index for k in ring]
    bm.free()
    boxuv(bm2, (rr.random(), rr.random()))
    for v in bm2.verts:
        v.co += Vector((rr.gauss(0, 1), rr.gauss(0, 1), rr.gauss(0, 1))) * 0.0018
    ob = finish(name, bm2, mat, group, True)
    ob.matrix_world = (
        Matrix.Translation(P(*c))
        @ Matrix.Rotation(tilt[0], 4, "X")
        @ Matrix.Rotation(tilt[1], 4, "Y")
        @ Matrix.Rotation(tilt[2], 4, "Z")
    )
    ob["ring"] = ring
    bpy.context.view_layer.update()
    return ob, dict(press=press, stiff=stiff, frames=frames)


def piping(ob, n, s, z0=None):
    """Self-piped seam: a 5 mm cord sewn round the upper edge of a settled cushion."""
    nx, ny, nz = n
    me = ob.data
    idx = ob["ring"]
    p = [me.vertices[i].co for i in idx]
    p = [(p[i - 1] + p[i] * 2 + p[(i + 1) % len(p)]) / 4 for i in range(len(p))]
    p.append(p[0])
    p.append(p[1])
    tube(ob.name + "_pipe", [(q.x, q.z, -q.y) for q in p], 0.0045, ob["mat"], "interior", n=8, caps=False)


def bake_obj(ob):
    ob.data.transform(ob.matrix_world)
    ob.matrix_world = Matrix.Identity(4)


def subsurf(ob, l=1):
    m = ob.modifiers.new("s", "SUBSURF")
    m.levels = m.render_levels = l
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    ob.modifiers.clear()
    ob.data = me


def sofa():
    g = "interior"
    x0, x1 = -2.3, 0.3
    z0, z1 = 3.80, 4.80
    base = box(
        "sofa_base", (x0 + 0.02, 0.10, z0 + 0.03), (x1 - 0.02, 0.27, z1 - 0.02), "linen", g, bev=0.018, seg=4
    )
    for x in (x0 + 0.14, x1 - 0.14):
        for z in (z0 + 0.12, z1 - 0.12):
            box("sofa_leg", (x - 0.03, 0, z - 0.03), (x + 0.03, 0.10, z + 0.03), "walnut", g, bev=0.003)

    def pad(n, a, b, bv=0.045):
        o = box(n, a, b, "linen", g, bev=bv, seg=6)
        m = o.modifiers.new("d", "DISPLACE")
        t = bpy.data.textures.new(n, "CLOUDS")
        t.noise_scale = 0.22
        m.texture = t
        m.strength = 0.010
        return o

    cols = [
        base,
        pad("arm_l", (x0, 0.10, z0 + 0.02), (x0 + 0.20, 0.62, z1)),
        pad("arm_r", (x1 - 0.20, 0.10, z0 + 0.02), (x1, 0.62, z1)),
        pad("sofa_back", (x0 + 0.02, 0.10, z1 - 0.19), (x1 - 0.02, 0.78, z1)),
    ]
    for o in cols[1:]:
        subsurf_apply(o)
    cu = []
    pipes = []
    wS = (x1 - x0 - 0.40) / 2
    for i in range(2):
        c = (x0 + 0.20 + wS * (i + 0.5), 0.355, 4.215)
        o, k = cushion(f"seat{i}", c, (wS - 0.012, 0.16, 0.80), "linen", 5.5, 10 + i, sub=30)
        settle(o, 20, cols, press=k["press"], stiff=60, bend=6, mass=0.06)
        cu.append(o)
        bake_obj(o)
        subsurf(o)
        pipes.append(o)
    for i in range(2):
        c = (x0 + 0.20 + wS * (i + 0.5), 0.70, 4.50)
        o, k = cushion(
            f"back{i}",
            c,
            (wS - 0.03, 0.15, 0.46),
            "linen",
            4.5,
            20 + i,
            tilt=(math.pi / 2 - 0.24, 0, (-0.01, 0.015)[i]),
            sub=28,
        )
        settle(o, 26, cols + cu[:2], press=k["press"], stiff=45, bend=4, mass=0.05)
        cu.append(o)
        bake_obj(o)
        subsurf(o)
        pipes.append(o)
    for i, (x, y, z, t, m) in enumerate(
        (
            (-0.13, 0.86, 4.16, (math.pi / 2 - 0.42, -0.04, -0.10), "linen_grey"),
            (-0.50, 0.86, 4.06, (math.pi / 2 - 0.46, 0.06, 0.16), "linen_throw"),
        )
    ):
        o, k = cushion(f"throw_cush{i}", (x, y, z), (0.44, 0.07, 0.44), m, 5.0, 30 + i, tilt=t, sub=24)
        settle(o, 26, cols + cu[:4], press=k["press"], stiff=45, bend=3, mass=0.05)
        cu.append(o)
        bake_obj(o)
        subsurf(o)
        pipes.append(o)
    # wool throw folded lengthwise over the right arm: follows the arm's section, folds deepen where it hangs free
    prof = [
        (-0.16, 0.512),
        (-0.02, 0.506),
        (0.045, 0.506),
        (0.078, 0.525),
        (0.084, 0.56),
        (0.092, 0.610),
        (0.125, 0.636),
        (0.20, 0.641),
        (0.275, 0.636),
        (0.312, 0.606),
        (0.320, 0.55),
        (0.324, 0.42),
        (0.328, 0.30),
        (0.331, 0.17),
    ]
    Q = [np.array(q) for q in prof]
    pts = []
    for i in range(len(Q) - 1):
        a_, b_, c_, d_ = Q[max(i - 1, 0)], Q[i], Q[i + 1], Q[min(i + 2, len(Q) - 1)]
        for t in np.arange(0, 1, 0.1):
            pts.append(
                0.5
                * (
                    (2 * b_)
                    + (c_ - a_) * t
                    + (2 * a_ - 5 * b_ + 4 * c_ - d_) * t * t
                    + (3 * b_ - a_ - 3 * c_ + d_) * t**3
                )
            )
    pts = np.array(pts + [Q[-1]])
    L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))]
    LT = L[-1]
    for layer, (w0, off, sl) in enumerate(((0.40, 0.0, 0.0), (0.385, 0.007, 0.018))):

        def dr(u, v):
            l = u * (LT - sl)
            x = np.interp(l, L, pts[:, 0])
            y = np.interp(l, L, pts[:, 1])
            x2 = np.interp(l + 0.01, L, pts[:, 0])
            y2 = np.interp(l + 0.01, L, pts[:, 1])
            tx, ty = x2 - x, y2 - y
            q = math.hypot(tx, ty) + 1e-6
            nx, ny = -ty / q, tx / q
            hang = max(0, (u - 0.62) / 0.38)
            lay = max(0, (0.22 - u) / 0.22)
            f = 0.0045 + 0.014 * hang + 0.006 * lay
            w = v * 2 * math.pi
            r_ = (
                f * (math.sin(w * 2.6 + u * 2.2 + 0.6) + 0.45 * math.sin(w * 5.3 - u * 3.1))
                + 0.003 * mn_(u * 5, v * 4)
                + off
                + 0.004
            )
            edge = 0.010 * mn_(u * 3 + layer * 3, v * 0 + 7)
            return (
                x + nx * max(r_, 0.001 + off),
                y + ny * max(r_, 0.001 + off),
                3.90 + 0.02 * u + (v - 0.5) * w0 * (1 - 0.10 * hang) + w0 / 2 + edge + 0.03 * (u - 0.5),
            )

        bl = grid(f"drape{layer}", 110, 60, dr, lambda u, v: (u * LT, v * w0), "linen_throw", g)
        m = bl.modifiers.new("so", "SOLIDIFY")
        m.thickness = 0.0045
        m.offset = 1
        subsurf_apply(bl)
    for i in range(46):  # fringe at the hanging end
        z = 3.925 + i * 0.0083
        a_ = random.Random(i).uniform(-0.004, 0.004)
        tube(
            "fringe",
            [(0.337 + a_, 0.186, z), (0.339 + a_, 0.160, z + a_), (0.336 - a_, 0.128, z + 2 * a_)],
            0.0014,
            "linen_throw",
            g,
            n=5,
        )
    for o in pipes:
        piping(o, (0, 0, 0), 1)
    for o in cu:
        o["cushion"] = o.name.startswith("seat")


def mn_(a, b):
    from mathutils import noise

    return noise.noise(Vector((a, b, 2.7)))


def subsurf_apply(ob):
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    ob.modifiers.clear()
    ob.data = me


def furniture():
    g = "interior"
    # flat-woven rug: slightly wavy edge, 5 mm
    grid(
        "rug",
        90,
        60,
        lambda u, v: (
            -2.75 + u * 3.5 + 0.004 * math.sin(v * 17),
            (
                0.0045 + 0.0012 * math.sin(u * 31 + v * 9) * math.sin(v * 23)
                if 0 < u < 1 and 0 < v < 1
                else 0.0005
            ),
            1.75 + v * 2.35 + 0.005 * math.sin(u * 21),
        ),
        lambda u, v: (u * 3.5, v * 2.35),
        "rug",
        g,
    )
    # coffee table: superellipse walnut slab on two offset drums
    cx, cz = -1.0, 2.95
    N = 96
    bm = bmesh.new()
    uv = bm.loops.layers.uv.verify()
    prof = [
        (0.955, 0.308),
        (0.985, 0.314),
        (0.998, 0.325),
        (1, 0.336),
        (0.998, 0.348),
        (0.990, 0.356),
        (0.975, 0.360),
    ]
    rings = []
    for s, h in prof:
        rings.append(
            [
                bm.verts.new(
                    P(
                        cx + 0.65 * s * math.copysign(abs(math.cos(a)) ** 0.72, math.cos(a)),
                        h,
                        cz
                        + 0.35 * (s if s > 0 else 0) * math.copysign(abs(math.sin(a)) ** 0.72, math.sin(a)),
                    )
                )
                for a in [2 * math.pi * k / N for k in range(N)]
            ]
        )
    for A, B_ in zip(rings, rings[1:]):
        for k in range(N):
            bm.faces.new((A[k], B_[k], B_[(k + 1) % N], A[(k + 1) % N]))
    bm.faces.new(rings[-1])
    bm.faces.new(rings[0][::-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    boxuv(bm)
    sharp(finish("ct_top", bm, "walnut", g, True), 50)
    for x, z, r in ((-1.27, 2.90, 0.17), (-0.70, 3.0, 0.13)):
        lathe(
            "ct_leg", [(r * 0.97, 0), (r, 0.006), (r, 0.30), (r * 0.985, 0.309)], (x, 0, z), "walnut", g, n=72
        )
    # magazines, not quite aligned, covers lifting at the corner
    y = 0.3602
    for i, (yw, dx, dz) in enumerate(((0.10, 0, 0), (-0.07, 0.012, -0.006), (0.32, -0.02, 0.018))):
        T = 0.007 + 0.002 * i
        q = (i % 2 * 0.5, i // 2 * 0.5)
        c, s = math.cos(yw), math.sin(yw)
        X, Z = -1.30 + dx, 2.93 + dz

        def f(u, v, h, X=X, Z=Z, c=c, s=s, y=y):
            a, b = (u - 0.5) * 0.225, (v - 0.5) * 0.29
            return (
                X + a * c - b * s,
                y + h + (0.006 * max(0, u - 0.55) ** 2 * 8 * max(0, v - 0.4) if i == 2 else 0),
                Z + a * s + b * c,
            )

        grid(
            f"mag{i}",
            10,
            10,
            lambda u, v: f(u, v, T),
            lambda u, v: (q[0] + 0.003 + u * 0.494, 1 - (q[1] + 0.003 + v * 0.494)),
            "mags",
            g,
        )
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1)
        bm.transform(
            Matrix.Translation(P(X, y + T / 2 - 0.0004, Z))
            @ Matrix.Rotation(-yw, 4, "Z")
            @ Matrix.Diagonal((0.223, 0.288, T - 0.0009, 1))
        )
        boxuv(bm)
        finish("mag_pages", bm, "paper", g)
        y += T + 0.0006
    lathe(
        "dish",
        [
            (0, 0.004),
            (0.05, 0.005),
            (0.075, 0.014),
            (0.082, 0.022),
            (0.084, 0.021),
            (0.078, 0.010),
            (0.052, 0),
            (0, 0),
        ],
        (-0.98, 0.36, 2.80),
        "ceramic_dark",
        g,
    )
    # travertine hearth bench with a slim linear recess on the left wall
    box("hearth", (-5.5, 0.0, 1.55), (-5.02, 0.40, 6.0), "travertine", g, bev=0.003, uvo=(0.2, 0.55))
    box("hearth_sh", (-5.5, 0, 1.57), (-5.05, 0.03, 5.98), "dark_gap", g, bev=0)
    append("potted_plant_02", (-4.93, 0.345, 0.95), 1.1, norm=0.84, name="plant_a", pick=(1, 2))
    lathe(
        "planter",
        [
            (0, 0),
            (0.205, 0),
            (0.222, 0.004),
            (0.232, 0.016),
            (0.272, 0.38),
            (0.276, 0.455),
            (0.275, 0.466),
            (0.268, 0.470),
            (0.258, 0.468),
            (0.254, 0.455),
            (0.248, 0.40),
            (0, 0.395),
        ],
        (-4.93, 0, 0.95),
        "planter",
        g,
        n=96,
    )
    credenza()
    append("ceramic_vase_02", (-5.26, 0.40, 5.45), 1.0, 0.9, name="vase_b")
    append("mid_century_lounge_chair", (-3.72, 0, 2.55), -1.12 + math.pi, norm=0.84, name="lounge")
    # art on the left wall
    y0, z0, w, h = 1.72, 3.75, 1.35, 1.35
    a = grid(
        "art",
        1,
        1,
        lambda u, v: (-5.462, y0 + h / 2 - v * h, z0 + w / 2 - u * w),
        lambda u, v: (u, 1 - v),
        "art",
        g,
    )
    for p, q in (
        ((-5.5, y0 - h / 2 - 0.02, z0 - w / 2 - 0.02), (-5.455, y0 - h / 2, z0 + w / 2 + 0.02)),
        ((-5.5, y0 + h / 2, z0 - w / 2 - 0.02), (-5.455, y0 + h / 2 + 0.02, z0 + w / 2 + 0.02)),
        ((-5.5, y0 - h / 2, z0 - w / 2 - 0.02), (-5.455, y0 + h / 2, z0 - w / 2)),
        ((-5.5, y0 - h / 2, z0 + w / 2), (-5.455, y0 + h / 2, z0 + w / 2 + 0.02)),
    ):
        box("frame", p, q, "oak_cab", g, bev=0.001)
    # floor lamp behind the sofa
    x, z = -2.66, 4.62
    lathe("lamp_b", [(0, 0.018), (0.13, 0.018), (0.14, 0.014), (0.14, 0)], (x, 0, z), "brushed", g)
    tube("lamp_p", [(x, 0.015, z), (x, 1.42, z)], 0.008, "brushed", g, n=14)
    lathe(
        "lamp_s",
        [(0.17, 1.36), (0.171, 1.36), (0.150, 1.66), (0.149, 1.66), (0.169, 1.361)],
        (x, 0, z),
        "lamp_shade",
        g,
        n=64,
    )


def credenza():
    """Wall-hung oak cabinet on the long back wall, dressed with a few things people actually keep there."""
    g = "interior"
    x0, x1, y0, y1, z0, z1 = -2.75, 0.45, 0.24, 0.66, 6.56, 7.0
    box("cz_top", (x0, y1 - 0.022, z0), (x1, y1, z1), "oak_cab", g, bev=0.0015)
    box("cz_bot", (x0, y0, z0 + 0.021), (x1, y0 + 0.022, z1), "oak_cab", g, bev=0.0015)
    box("cz_l", (x0, y0, z0 + 0.021), (x0 + 0.022, y1 - 0.022, z1), "oak_cab", g, bev=0.0015, rot=math.pi / 2)
    box("cz_r", (x1 - 0.022, y0, z0 + 0.021), (x1, y1 - 0.022, z1), "oak_cab", g, bev=0.0015, rot=math.pi / 2)
    box("cz_in", (x0 + 0.03, y0 + 0.03, z0 + 0.05), (x1 - 0.03, y1 - 0.03, z1 - 0.01), "dark_gap", g, bev=0)
    w = (x1 - x0) / 4
    for i in range(4):
        box(
            "cz_front",
            (x0 + i * w + 0.0015, y0, z0),
            (x0 + (i + 1) * w - 0.0015, y1 - 0.030, z0 + 0.020),
            "oak_cab",
            g,
            bev=0.0012,
            uvo=(0.1 + i * w, 0.37),
        )
    y = y1
    for i, (w_, d, h, m, yw) in enumerate(
        (
            (0.29, 0.235, 0.031, "book_a", 0.03),
            (0.27, 0.225, 0.024, "book_b", -0.05),
            (0.235, 0.18, 0.019, "book_c", 0.11),
        )
    ):
        X, Z = -2.05, 6.78
        box(
            "bk_p",
            (X - w_ / 2 + 0.004, y + 0.003, Z - d / 2 + 0.004),
            (X + w_ / 2 - 0.004, y + h - 0.003, Z + d / 2 - 0.004),
            "paper",
            g,
            bev=0.0005,
            yaw=yw,
            smooth=False,
        )
        for a, b in ((0, 0.003), (h - 0.003, h)):
            box(
                "bk_c",
                (X - w_ / 2, y + a, Z - d / 2),
                (X + w_ / 2, y + b, Z + d / 2),
                m,
                g,
                bev=0.0012,
                yaw=yw,
            )
        y += h + 0.0004
    lathe(
        "stone",
        [(0, 0), (0.030, 0.003), (0.047, 0.018), (0.050, 0.030), (0.043, 0.046), (0.022, 0.056), (0, 0.058)],
        (-2.03, y, 6.79),
        "limestone",
        g,
        n=40,
    )
    lathe(
        "vase_t",
        [
            (0, 0),
            (0.052, 0),
            (0.060, 0.004),
            (0.083, 0.075),
            (0.088, 0.14),
            (0.070, 0.215),
            (0.036, 0.262),
            (0.031, 0.285),
            (0.035, 0.305),
            (0.032, 0.306),
            (0.027, 0.286),
            (0.030, 0.262),
            (0, 0.20),
        ],
        (-0.10, y1, 6.80),
        "planter",
        g,
        n=72,
    )
    rr = random.Random(12)
    for i in range(5):  # dried stems
        a = rr.uniform(0, 6.28)
        q = [
            (
                -0.10 + math.cos(a) * (0.004 + 0.13 * t * t) * rr.uniform(0.8, 1.1),
                y1 + 0.10 + t * rr.uniform(0.50, 0.55),
                6.80 + math.sin(a) * (0.004 + 0.07 * t * t),
            )
            for t in [k / 9 for k in range(10)]
        ]
        tube("stem", q, 0.0016, "twig_dry", g, n=6)
        for k in range(26):
            t = 0.62 + 0.38 * k / 25
            j = min(8, int(t * 9))
            f = t * 9 - j
            c = [q[j][m] * (1 - f) + q[j + 1][m] * f for m in range(3)]
            b = rr.uniform(0, 6.28)
            tube(
                "awn",
                [
                    c,
                    (c[0] + 0.012 * math.cos(b), c[1] + 0.018, c[2] + 0.012 * math.sin(b)),
                    (c[0] + 0.017 * math.cos(b), c[1] + 0.036, c[2] + 0.017 * math.sin(b)),
                ],
                0.0011,
                "twig_dry",
                g,
                n=4,
                rad=[0.0006, 0.0017, 0.0004],
            )
    lathe(
        "bowl",
        [
            (0, 0.006),
            (0.05, 0.007),
            (0.10, 0.030),
            (0.125, 0.062),
            (0.128, 0.061),
            (0.104, 0.024),
            (0.055, 0),
            (0, 0),
        ],
        (-1.15, y1, 6.77),
        "ceramic_dark",
        g,
        n=72,
    )


def mug():  # authored at the origin of its base, handle toward +X
    g = "mug"
    prof = [
        (0, 0.003),
        (0.026, 0.003),
        (0.028, 0),
        (0.031, 0),
        (0.0355, 0.004),
        (0.0395, 0.016),
        (0.041, 0.035),
        (0.041, 0.090),
        (0.0403, 0.0944),
        (0.039, 0.095),
        (0.0378, 0.0942),
        (0.0375, 0.090),
        (0.0375, 0.012),
        (0.032, 0.007),
        (0, 0.006),
    ]
    lathe("mug_body", prof, (0, 0, 0), "ceramic", g, n=72)["lm"] = False
    pts = [
        (0.0395, 0.074, 0),
        (0.052, 0.077, 0),
        (0.063, 0.072, 0),
        (0.069, 0.060, 0),
        (0.069, 0.044, 0),
        (0.063, 0.031, 0),
        (0.052, 0.024, 0),
        (0.0395, 0.026, 0),
    ]
    import itertools

    q = [Vector(p) for p in pts]
    out = []
    for i in range(len(q) - 1):
        a, b, c, d = q[max(i - 1, 0)], q[i], q[i + 1], q[min(i + 2, len(q) - 1)]
        for t in [k / 6 for k in range(6)]:
            out.append(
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
    out.append(tuple(q[-1]))
    tube("mug_handle", out, 0.0052, "ceramic", g, n=16, lm=False)
    lathe("coffee", [(0, 0.072), (0.0374, 0.072)], (0, 0, 0), "coffee", g, n=48, lm=False)


def build():
    import time

    for f in (shell, sliding_door, kitchen, furniture, sofa, mug):
        t = time.time()
        f()
        print(f.__name__, round(time.time() - t, 1), "s", flush=True)


if __name__ == "__main__":
    bpy.ops.wm.read_factory_settings(use_empty=True)
    build()
    from sofafit import objects

    objects()
    bpy.ops.wm.save_as_mainfile(filepath=B + "house.blend")
