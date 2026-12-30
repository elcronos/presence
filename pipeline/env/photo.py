"""Surface and planting upgrades for the offline clip, applied to the loaded env.blend after look.shade().
Kept apart from the engine's textures: the playable page's light bake and splats were made from the originals.
"""

import os

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
import sys, os
from look import *
from textures import noise, ss, h2n

B = ROOT + "/build/"


def save(name, a, srgb):
    n = a.shape[0]
    p = T + name + ".png"
    im = bpy.data.images.new(name, n, n, alpha=False, float_buffer=False)
    im.colorspace_settings.name = "sRGB" if srgb else "Non-Color"
    v = np.clip(a, 0, 1)
    v = np.where(v <= 0.0031308, v * 12.92, 1.055 * v ** (1 / 2.4) - 0.055) if srgb else v
    im.pixels.foreach_set(np.concatenate([v[::-1], np.ones((n, n, 1))], -1).astype(np.float32).ravel())
    im.filepath_raw = p
    im.file_format = "PNG"
    im.save()
    bpy.data.images.remove(im)


def stone(n=4096, m=1.8):
    """Honed vein-cut travertine: many thin, crisp strata, filled pits and short open pores along them. No cloudy patches."""
    y = np.arange(n)[:, None] / n
    w = noise(n, 3.2, 31, 1, 1) * 0.0050 + noise(n, 2.8, 32, 8, 1) * 0.0006
    yy = (y + w) % 1
    r = np.random.default_rng(5)
    prof = np.zeros(8192)
    for o, a in ((24, 1.0), (70, 0.8), (190, 0.6), (520, 0.38)):
        k = r.normal(size=o)
        prof += a * np.interp(np.arange(8192) / 8192 * o, np.arange(o + 1), np.r_[k, k[0]])
    prof = (prof - prof.mean()) / prof.std()
    band = np.interp(yy.ravel() * 8192, np.arange(8193), np.r_[prof, prof[0]]).reshape(n, n)
    band = 0.62 * band + 0.42 * noise(n, 2.7, 33, 5, 1) + 0.22 * noise(n, 1.9, 38, 3, 1)
    t = ss(-2.6, 2.6, band)[..., None]
    col = np.array([0.43, 0.365, 0.285]) * (1 - t) + np.array([0.635, 0.580, 0.495]) * t
    col = col * (1 + 0.018 * noise(n, 1.0, 34)[..., None])
    p = noise(n, 1.1, 35, 8, 1.6) - 0.35 * band
    op = ss(2.5, 2.8, p)
    fl = ss(1.9, 2.3, noise(n, 1.3, 36, 5, 1.4) - 0.3 * band) * (1 - op)
    col = col * (1 - 0.60 * op[..., None]) * (1 - 0.16 * fl[..., None])
    save("stone_photo_a", col, True)
    nx, ny = h2n(-0.0009 * op + 0.00001 * noise(n, 1.5, 37), m, n)
    save(
        "stone_photo_n",
        np.stack(
            [nx * 0.5 + 0.5, ny * 0.5 + 0.5, np.clip(0.30 + 0.35 * op + 0.10 * fl + 0.02 * band, 0, 1)], -1
        ),
        False,
    )


def nodes(k):
    nt = bpy.data.materials[k].node_tree
    N = nt.nodes
    return (
        nt,
        N,
        nt.links,
        next(x for x in N if x.type == "BSDF_PRINCIPLED"),
        next(x for x in N if x.type == "MIX"),
    )


def math_(nt, op, a, b, clamp=False):
    m = nt.nodes.new("ShaderNodeVectorMath")
    m.operation = op
    for i, v in ((0, a), (1, b)):
        if isinstance(v, tuple):
            m.inputs[i].default_value = v
        else:
            nt.links.new(v, m.inputs[i])
    return m.outputs[0]


def oak(k, mean, target, grain, board, rough=None):
    """Raise the veneer scan's grain contrast around its mean, set the honey colour, and let whole boards differ."""
    nt, N, L, b, mix = nodes(k)
    tex = mix.inputs[6].links[0].from_socket
    tint = mix.inputs[7].links[0].from_socket
    a = math_(nt, "DIVIDE", tex, mean)
    a = math_(nt, "POWER", a, (grain,) * 3)
    a = math_(nt, "MULTIPLY", a, target)
    c = math_(nt, "POWER", tint, (board,) * 3)
    L.new(math_(nt, "MULTIPLY", a, c), b.inputs["Base Color"])
    if rough:
        s = b.inputs["Roughness"].links[0].from_socket
        m = N.new("ShaderNodeMath")
        m.operation = "MULTIPLY"
        m.inputs[1].default_value = rough
        L.new(s, m.inputs[0])
        L.new(m.outputs[0], b.inputs["Roughness"])


def swap(k, a, n):
    nt, N, *_ = nodes(k)
    q = [x for x in N if x.type == "TEX_IMAGE"]
    for x in q:
        f = n if x.image.name.startswith(k + "_n") else a
        x.image = bpy.data.images.load(T + f + ".png", check_existing=True)
        x.image.colorspace_settings.name = "Non-Color" if f == n else "sRGB"


def trees():
    """The neighbours' trees: two broadleaf kinds, denser and lower, standing in groups."""
    src = {}
    for k, only in (("island_tree_01", None), ("island_tree_02", None)):
        with bpy.data.libraries.load(B + f"models/{k}/{k}.blend") as (s, d):
            d.objects = s.objects
        obs = [o for o in d.objects if o and o.type == "MESH"]
        obs = [o for o in obs if o.name.split(".")[0].endswith("LOD0")] or obs
        o = max(obs, key=lambda q: len(q.data.polygons))
        src[k] = (o.data, min(v[2] for v in o.bound_box), max(v[2] for v in o.bound_box))
        print(
            "tree",
            k,
            o.name,
            len(o.data.polygons),
            [round(x, 1) for x in o.dimensions],
            [m.name for m in o.data.materials],
            flush=True,
        )
        for q in d.objects:
            if q:
                bpy.data.objects.remove(q)
    C = bpy.data.collections["distant"]
    for o in list(C.objects):
        bpy.data.objects.remove(o)
    r = random.Random(4)
    for i, (k, x, z, h) in enumerate(
        (
            ("island_tree_02", -10.5, -15.5, 5.2),
            ("island_tree_01", -6.2, -18.5, 7.4),
            ("island_tree_01", -1.0, -20, 7.0),
            ("island_tree_02", 1.9, -15.8, 4.3),
            ("island_tree_01", 5.6, -17.2, 6.6),
            ("island_tree_01", 11.0, -18, 6.4),
            ("island_tree_02", 9.0, -14.2, 4.9),
            ("island_tree_02", 13.5, -9.5, 5.0),
            ("island_tree_01", -15.5, -12, 6.8),
            ("island_tree_01", -13, -24, 8.5),
            ("island_tree_01", 3.5, -27, 8.8),
            ("island_tree_02", -3.4, -16.4, 3.9),
            ("island_tree_01", 17, -22, 8.0),
        )
    ):
        me, lo, hi = src[k]
        s = h / (hi - lo)
        o = bpy.data.objects.new(f"dist{i}", me)
        C.objects.link(o)
        a = r.uniform(0, 6.28)
        for j, (da, ds, dx, dz) in enumerate(
            (
                (0, 1, 0, 0),
                (2.1, 0.93, 0.35, 0.2),
                (4.0, 0.84, -0.3, -0.35),
                (1.1, 0.78, 0.55, -0.25),
                (5.2, 0.70, -0.6, 0.3),
                (3.1, 0.62, 0.1, 0.55),
            )
        ):  # three crowns grown into one another close the gaps
            q = o if j == 0 else bpy.data.objects.new(f"dist{i}_{j}", me)
            if j:
                C.objects.link(q)
            q.matrix_world = (
                Matrix.Translation(P(x + dx, -0.4, z + dz))
                @ Matrix.Rotation(a + da, 4, "Z")
                @ Matrix.Scale(s * ds, 4)
                @ Matrix.Translation((0, 0, -lo))
            )


def farleaf():
    for m in {
        m
        for o in bpy.data.collections["distant"].objects
        for m in o.data.materials
        if m and m.use_nodes and "lea" in m.name.lower()
    }:
        nt = m.node_tree
        print("farleaf", m.name)
        for i in [
            x
            for x in nt.nodes
            if x.type == "TEX_IMAGE" and x.image and x.image.colorspace_settings.name == "sRGB"
        ]:
            to = [l.to_socket for l in i.outputs[0].links]
            if not to:
                continue
            h = nt.nodes.new("ShaderNodeHueSaturation")
            h.inputs["Hue"].default_value = 0.522
            h.inputs["Saturation"].default_value = 0.72
            h.inputs["Value"].default_value = 0.85
            nt.links.new(i.outputs[0], h.inputs["Color"])
            for q in to:
                nt.links.new(h.outputs[0], q)


def strip():
    """The warm lamp strip under the wall cupboards, about 1000 lumens a metre in the scene's units (one unit is about 4500 lux)."""
    v = [
        o.matrix_world @ Vector(c)
        for o in bpy.data.objects
        if o.name.split(".")[0] == "under"
        for c in o.bound_box
    ]
    x0, x1 = min(q.x for q in v), max(q.x for q in v)
    y = -min(-q.y for q in v)
    z = min(q.z for q in v)
    w = x1 - x0 - 0.06
    l = bpy.data.lights.new("strip", "AREA")
    l.shape = "RECTANGLE"
    l.size = w
    l.size_y = 0.008
    l.energy = 0.24 * w
    l.color = (1.0, 0.70, 0.42)
    o = bpy.data.objects.new("strip", l)
    bpy.context.scene.collection.objects.link(o)
    o.location = ((x0 + x1) / 2, y - 0.05, z - 0.004)
    print("strip", round(w, 2), [round(q, 2) for q in o.location], flush=True)


def border():
    """The bed along the fence filled in: broad shrubs that touch and overlap, low mats spilling over the edge, gaps left where they fall."""
    from house import append
    from garden import lawnH

    g = random.Random(21)
    src = {}
    for n, k, o in (
        ("sa", "shrub_02", "shrub_02_a_LOD0"),
        ("sb", "shrub_02", "shrub_02_b_LOD0"),
        ("sc", "shrub_02", "shrub_02_c_LOD0"),
        ("bu", "searsia_burchellii", "searsia_burchellii_small_LOD0"),
        ("ma", "leipoldtia_schultzei", "leipoldtia_schultzei_Small_LOD0"),
        ("di", "didelta_spinosa", "didelta_spinosa_small_LOD0"),
    ):
        append(k, (0, 0, 0), 0, 1.0, group="exterior", only=o, name="shrub_fill_" + n)
        src[n] = next(q for q in bpy.data.objects if q.name.startswith("shrub_fill_" + n))
    for n, x, z, s in (
        ("bu", -5.2, -10.0, 0.95),
        ("sc", -4.1, -9.75, 0.95),
        ("sa", -3.1, -9.95, 1.05),
        ("ma", -3.7, -9.25, 0.8),
        ("bu", -0.75, -10.05, 0.72),
        ("sb", 0.1, -9.8, 0.85),
        ("sc", 0.95, -9.7, 0.8),
        ("ma", 0.45, -9.2, 0.7),
        ("sa", 2.2, -9.95, 1.15),
        ("sb", 2.75, -9.5, 0.7),
        ("bu", 4.9, -10.0, 1.0),
        ("sc", 5.7, -9.5, 1.0),
        ("ma", 3.6, -9.2, 0.85),
        ("sa", 6.45, -7.7, 1.0),
        ("bu", 6.6, -6.9, 0.75),
        ("sb", 6.35, -5.0, 0.95),
        ("ma", 5.95, -6.2, 0.7),
        ("sc", 6.5, -4.5, 0.8),
        ("di", 6.3, -8.3, 0.9),
        ("sb", -6.5, -8.4, 1.0),
        ("bu", -6.6, -7.2, 0.8),
        ("sc", -6.45, -6.2, 0.85),
        ("ma", -6.05, -5.4, 0.7),
        ("di", -6.3, -4.6, 0.8),
        ("sc", -2.2, -9.7, 0.8),
        ("sb", -4.7, -9.45, 0.8),
        ("sc", 1.6, -9.55, 0.75),
        ("sa", 0.45, -10.05, 0.95),
        ("sb", 3.9, -9.65, 0.8),
        ("sc", -0.3, -9.5, 0.7),
    ):
        k = 1.0 if n in ("ma", "di") else 1.4
        o = bpy.data.objects.new("shrub_fill", src[n].data)
        bpy.data.collections["exterior"].objects.link(o)
        o.matrix_world = (
            Matrix.Translation(P(x, lawnH(x, z) - 0.04, z))
            @ Matrix.Rotation(g.uniform(0, 6.28), 4, "Z")
            @ Matrix.Diagonal(
                (k * s * g.uniform(0.92, 1.1), k * s * g.uniform(0.92, 1.1), k * s * g.uniform(0.72, 0.9), 1)
            )
        )

    # what real beds have and thin ones lack: a closed back row that hides the fence's foot, and a middle row leaning into it
    def fill(n, x, z, s, h):
        o = bpy.data.objects.new("shrub_fill", src[n].data)
        bpy.data.collections["exterior"].objects.link(o)
        o.matrix_world = (
            Matrix.Translation(P(x, lawnH(x, z) - 0.05, z))
            @ Matrix.Rotation(g.uniform(0, 6.28), 4, "Z")
            @ Matrix.Rotation(g.gauss(0, 0.10), 4, "X")
            @ Matrix.Diagonal(
                (s * g.uniform(0.9, 1.15), s * g.uniform(0.9, 1.15), h * g.uniform(0.8, 1.2), 1)
            )
        )

    def row(pts, kinds, s, h, skip):
        run = 0
        n = kinds[0]
        for x, z in pts:
            if run <= 0:
                n = g.choice(kinds)
                run = g.randint(2, 5)  # the same plant a few times, then another
            run -= 1
            if g.random() > skip:
                fill(
                    n,
                    x + g.gauss(0, 0.10),
                    z + g.gauss(0, 0.09),
                    s * g.uniform(0.75, 1.2),
                    h * g.uniform(0.75, 1.2),
                )

    ar = lambda a, b, d: [a + d * i for i in range(int((b - a) / d) + 1)]
    for q in (
        [(x, -10.12) for x in ar(-6.3, 6.3, 0.52)],
        [(6.62, z) for z in ar(-9.8, -4.1, 0.52)],
        [(-6.66, z) for z in ar(-9.8, -3.7, 0.52)],
    ):
        row(q, ("sa", "sb", "sc", "sa", "bu"), 1.45, 1.35, 0.06)
    for q in (
        [(x, -9.62) for x in ar(-6.0, 6.0, 0.50)],
        [(6.16, z) for z in ar(-9.4, -4.0, 0.55)],
        [(-6.24, z) for z in ar(-9.4, -3.9, 0.55)],
    ):
        row(q, ("sb", "sc", "ma", "di", "sb"), 1.0, 0.78, 0.16)
    for q in src.values():
        bpy.data.objects.remove(q)


def shrubs():
    """The scanned shrub's young leaves are lime green; in dry coastal light they are greyer and darker."""
    for m in bpy.data.materials:
        if not m.use_nodes or not m.name.startswith(("searsia_lucida", "didelta", "shrub_0")):
            continue
        nt = m.node_tree
        for i in [
            x
            for x in nt.nodes
            if x.type == "TEX_IMAGE" and x.image and x.image.colorspace_settings.name == "sRGB"
        ]:
            to = [l.to_socket for l in i.outputs[0].links]
            if not to:
                continue
            h = nt.nodes.new("ShaderNodeHueSaturation")
            h.inputs["Hue"].default_value = 0.493
            h.inputs["Saturation"].default_value = 0.78
            h.inputs["Value"].default_value = 0.95 if m.name.startswith("shrub_02") else 0.82
            nt.links.new(i.outputs[0], h.inputs["Color"])
            for q in to:
                nt.links.new(h.outputs[0], q)


def details():
    """Printed covers, a framed photograph on the empty kitchen wall, a light switch, buttons on the remote, a bent-wire kettle handle."""
    nt, N, *_ = nodes("mags")
    for x in N:
        if x.type == "TEX_IMAGE" and x.image.name.startswith("mags_a"):
            x.image = bpy.data.images.load(T + "mags_photo.png", check_existing=True)
            x.image.colorspace_settings.name = "sRGB"
    m = bpy.data.materials.new("print_photo")
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Roughness"].default_value = 0.12
    i = m.node_tree.nodes.new("ShaderNodeTexImage")
    i.image = bpy.data.images.load(T + "print_photo.png")
    m.node_tree.links.new(i.outputs[0], b.inputs["Base Color"])
    y, z, w, h = 1.52, 5.30, 0.60, 0.80
    x = 5.5
    q = [
        (x - 0.014, y - h / 2, z - w / 2),
        (x - 0.014, y - h / 2, z + w / 2),
        (x - 0.014, y + h / 2, z + w / 2),
        (x - 0.014, y + h / 2, z - w / 2),
    ]
    me = bpy.data.meshes.new("print")
    me.from_pydata([tuple(P(*v)) for v in q], [], [(0, 1, 2, 3)])
    u = me.uv_layers.new()
    for l, c in zip(u.data, ((0, 0), (1, 0), (1, 1), (0, 1))):
        l.uv = c
    me.materials.append(m)
    o = bpy.data.objects.new("print", me)
    bpy.data.collections["interior"].objects.link(o)
    f = 0.016
    for a, c in (
        ((x - 0.026, y - h / 2 - f, z - w / 2 - f), (x, y - h / 2, z + w / 2 + f)),
        ((x - 0.026, y + h / 2, z - w / 2 - f), (x, y + h / 2 + f, z + w / 2 + f)),
        ((x - 0.026, y - h / 2, z - w / 2 - f), (x, y + h / 2, z - w / 2)),
        ((x - 0.026, y - h / 2, z + w / 2), (x, y + h / 2, z + w / 2 + f)),
    ):
        box("frame", a, c, "steel_black", bev=0.0015)
    box("switch2", (x - 0.009, 1.02, 6.02), (x, 1.136, 6.09), "plastic_white", bev=0.003)
    box("rocker2", (x - 0.012, 1.06, 6.043), (x - 0.008, 1.096, 6.067), "plastic_white", bev=0.001)
    r = [o for o in bpy.data.objects if o.name.startswith("dr_remote")][0]
    v = [r.matrix_world @ q.co for q in r.data.vertices]
    c = sum(v, Vector()) / len(v)
    A = np.array([list(q - c) for q in v])
    d = np.linalg.svd(A[:, :2], full_matrices=False)[2]
    L, S = Vector((*d[0], 0)), Vector((*d[1], 0))
    top = max(q.z for q in v)
    for i in range(6):
        for j in (-1, 0, 1):
            if i == 1 and j:
                continue
            q = c + L * (-0.060 + i * 0.021) + S * (j * 0.0095)
            lathe(
                "btn",
                [(0, 0.0012), (0.0024 if i != 1 else 0.0062, 0.0012), (0.0030 if i != 1 else 0.0070, 0)],
                (q.x, top - 0.0002, -q.y),
                "plastic_white" if (i, j) == (0, 0) else "alu_dark",
                n=20,
            )


def handle():
    for o in [o for o in bpy.data.objects if o.name.startswith("dr_khandle")]:
        bpy.data.objects.remove(o)
    k = [
        (0.070, 1.020),
        (0.088, 1.075),
        (0.070, 1.120),
        (0.030, 1.142),
        (-0.015, 1.142),
        (-0.050, 1.120),
        (-0.066, 1.075),
        (-0.068, 1.030),
    ]
    k = [tuple(2 * k[0][i] - k[1][i] for i in (0, 1))] + k + [tuple(2 * k[-1][i] - k[-2][i] for i in (0, 1))]
    p = []
    for i in range(1, len(k) - 2):
        for u in np.arange(0, 1, 0.1):
            p.append(
                tuple(
                    0.5
                    * (
                        2 * k[i][q]
                        + (k[i + 1][q] - k[i - 1][q]) * u
                        + (2 * k[i - 1][q] - 5 * k[i][q] + 4 * k[i + 1][q] - k[i + 2][q]) * u * u
                        + (3 * k[i][q] - k[i - 1][q] - 3 * k[i + 1][q] + k[i + 2][q]) * u**3
                    )
                    for q in (0, 1)
                )
            )
    tube("dr_khandle", [(3.36 + a, b, 6.74) for a, b in p], 0.0055, "walnut", n=20)


def walls():
    """Roller stipple under a millimetre high, and a trowelled wall's slow unevenness, which raking light picks out."""
    nt, N, L, b, mix = nodes("plaster")
    g = N.new("ShaderNodeNewGeometry")
    old = b.inputs["Normal"].links[0].from_socket if b.inputs["Normal"].links else None
    for sc, d, st in ((420.0, 0.00022, 1.0), (5.0, 0.0011, 1.0)):
        t = N.new("ShaderNodeTexNoise")
        t.inputs["Scale"].default_value = sc
        t.inputs["Detail"].default_value = 2
        L.new(g.outputs["Position"], t.inputs["Vector"])
        u = N.new("ShaderNodeBump")
        u.inputs["Distance"].default_value = d
        u.inputs["Strength"].default_value = st
        L.new(t.outputs[0], u.inputs["Height"])
        if old:
            L.new(old, u.inputs["Normal"])
        old = u.outputs[0]
    L.new(old, b.inputs["Normal"])


def plant():
    """Glossy leaves that pass some light: the scan's colour alone renders almost black in a dim corner."""
    ms = {
        m
        for o in bpy.data.objects
        if o.name.startswith("plant_a_")
        for m in o.data.materials
        if m and "lea" in m.name.lower()
    }
    for m in ms:
        nt = m.node_tree
        L = nt.links
        i = next(
            x
            for x in nt.nodes
            if x.type == "TEX_IMAGE"
            and x.image
            and x.image.colorspace_settings.name == "sRGB"
            and x.outputs[0].links
        )
        to = [l.to_socket for l in i.outputs[0].links]
        h = nt.nodes.new("ShaderNodeHueSaturation")
        h.inputs["Value"].default_value = 2.1
        h.inputs["Saturation"].default_value = 0.9
        L.new(i.outputs[0], h.inputs["Color"])
        [L.new(h.outputs[0], q) for q in to]
        o = next(x for x in nt.nodes if x.type == "OUTPUT_MATERIAL" and x.is_active_output)
        f = o.inputs[0].links[0].from_socket
        tr = nt.nodes.new("ShaderNodeBsdfTranslucent")
        a = nt.nodes.new("ShaderNodeAddShader")
        w = nt.nodes.new("ShaderNodeMix")
        w.data_type = "RGBA"
        w.blend_type = "MULTIPLY"
        w.inputs[0].default_value = 1
        w.inputs[7].default_value = (0.45, 0.6, 0.2, 1)
        L.new(h.outputs[0], w.inputs[6])
        L.new(w.outputs[2], tr.inputs[0])
        alpha = [
            l.from_socket for x in nt.nodes if x.type == "BSDF_PRINCIPLED" for l in x.inputs["Alpha"].links
        ]
        for x in nt.nodes:
            if x.type == "BSDF_PRINCIPLED" and not x.inputs["Roughness"].links:
                x.inputs["Roughness"].default_value = 0.32
        if not alpha:
            L.new(f, a.inputs[0])
            L.new(tr.outputs[0], a.inputs[1])
            L.new(a.outputs[0], o.inputs[0])
        print("plant", m.name, bool(alpha), flush=True)


def curtains():
    """Sheer linen drawn back to both ends of the track: loose pleats, tighter at the heading, just clear of the floor."""
    m = bpy.data.materials.new("sheer")
    m.use_nodes = True
    nt = m.node_tree
    N = nt.nodes
    L = nt.links
    N.clear()
    o = N.new("ShaderNodeOutputMaterial")
    d = N.new("ShaderNodeBsdfDiffuse")
    t = N.new("ShaderNodeBsdfTranslucent")
    c = N.new("ShaderNodeBsdfTransparent")
    a = N.new("ShaderNodeMixShader")
    e = N.new("ShaderNodeMixShader")
    d.inputs[0].default_value = (0.74, 0.71, 0.65, 1)
    t.inputs[0].default_value = (0.70, 0.66, 0.58, 1)
    a.inputs[0].default_value = 0.45
    e.inputs[0].default_value = 0.80
    u = N.new("ShaderNodeUVMap")
    w = N.new("ShaderNodeTexNoise")
    w.inputs["Scale"].default_value = 1.0
    mp = N.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (900, 60, 1)
    L.new(u.outputs[0], mp.inputs[0])
    L.new(mp.outputs[0], w.inputs["Vector"])
    r = N.new("ShaderNodeMapRange")
    r.inputs[1].default_value = 0.3
    r.inputs[2].default_value = 0.7
    r.inputs[3].default_value = 0.66
    r.inputs[4].default_value = 0.94
    L.new(w.outputs[0], r.inputs[0])
    sv = N.new("ShaderNodeSeparateXYZ")
    L.new(u.outputs[0], sv.inputs[0])
    hem = val(
        nt,
        "MAXIMUM",
        val(nt, "GREATER_THAN", sv.outputs[1], 2.555),
        val(nt, "LESS_THAN", sv.outputs[1], 0.075),
    )
    seam = val(nt, "LESS_THAN", val(nt, "ABSOLUTE", val(nt, "SUBTRACT", sv.outputs[1], 2.555)), 0.0018)
    L.new(val(nt, "MAXIMUM", r.outputs[0], val(nt, "MULTIPLY", hem, 0.985)), e.inputs[0])
    L.new(
        val(nt, "SUBTRACT", 0.45, val(nt, "MULTIPLY", hem, 0.17)), a.inputs[0]
    )  # hem and heading are doubled cloth: they hold back more light
    dk = N.new("ShaderNodeMix")
    dk.data_type = "RGBA"
    dk.inputs[6].default_value = (0.74, 0.71, 0.65, 1)
    dk.inputs[7].default_value = (0.40, 0.37, 0.32, 1)
    L.new(seam, dk.inputs[0])
    L.new(dk.outputs[2], d.inputs[0])
    L.new(d.outputs[0], a.inputs[1])
    L.new(t.outputs[0], a.inputs[2])
    L.new(c.outputs[0], e.inputs[1])
    L.new(a.outputs[0], e.inputs[2])
    L.new(e.outputs[0], o.inputs[0])
    for name, seed, x in (("sheer_l", 3, -3.43), ("sheer_r", 8, 3.44)):  # shaped by drape.py
        k = np.load((ROOT + f"/build/sheer{seed}.npz"))
        co = k["co"].astype(float).copy()
        g_ = np.random.default_rng(seed)
        f_ = (
            lambda a, q: sum(
                np.sin(a[:, 0] * q * w1 + a[:, 1] * w2 + p0)
                for w1, w2, p0 in zip(
                    g_.uniform(0.6, 1.7, 5), g_.uniform(-2.2, 2.2, 5), g_.uniform(0, 6.28, 5)
                )
            )
            / 5
        )
        h_ = np.clip(1 - co[:, 1] / 2.6, 0, 1)[:, None]
        c0 = co.copy()
        co[:, 0] += 0.055 * h_[:, 0] ** 0.8 * f_(c0, 7.0)
        co[:, 2] += 0.040 * h_[:, 0] * f_(c0, 10.0) + 0.0045 * f_(c0 * np.array([1, 5, 1]), 38.0)
        co[:, 1] += 0.022 * h_[:, 0] ** 3 * f_(c0, 8.0) + 0.006 * h_[:, 0]
        me = bpy.data.meshes.new(name)
        me.from_pydata(
            [tuple(P(float(x + q[0]), float(q[1] + 0.014), float(0.120 + q[2]))) for q in co],
            [],
            k["faces"].tolist(),
        )
        uv = me.uv_layers.new(name="UVMap")
        idx = np.array([l.vertex_index for l in me.loops])
        uv.data.foreach_set("uv", k["uv"][idx].astype(np.float32).ravel())
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
        me.materials.append(m)
        ob = bpy.data.objects.new(name, me)
        bpy.data.collections["interior"].objects.link(ob)


def glassdust():
    """A thin uneven film on the panes that lights up a little where the sun strikes it."""
    nt = bpy.data.materials["glass"].node_tree
    N = nt.nodes
    L = nt.links
    o = next(x for x in N if x.type == "OUTPUT_MATERIAL")
    f = o.inputs[0].links[0].from_socket
    d = N.new("ShaderNodeBsdfTranslucent")
    d.inputs[0].default_value = (0.8, 0.8, 0.78, 1)
    x = N.new("ShaderNodeMixShader")
    g = N.new("ShaderNodeNewGeometry")
    t = N.new("ShaderNodeTexNoise")
    t.inputs["Scale"].default_value = 3.5
    t.inputs["Detail"].default_value = 8
    t.inputs["Roughness"].default_value = 0.7
    r = N.new("ShaderNodeMapRange")
    r.inputs[1].default_value = 0.42
    r.inputs[2].default_value = 0.75
    r.inputs[3].default_value = 0.0002
    r.inputs[4].default_value = 0.0022
    L.new(g.outputs["Position"], t.inputs["Vector"])
    L.new(t.outputs[0], r.inputs[0])
    L.new(r.outputs[0], x.inputs[0])
    L.new(f, x.inputs[1])
    L.new(d.outputs[0], x.inputs[2])
    L.new(x.outputs[0], o.inputs[0])


def bark():
    """Old olive bark at arm's length: plates split by long cracks, dark in the hollows, pale and lichened on the ridges."""
    o = bpy.data.objects["olive_wood"]
    m = o.data.materials[0].copy()
    m.name = "bark_near"
    o.data.materials[0] = m
    nt = m.node_tree
    L = nt.links
    N = nt.nodes
    b = next(x for x in N if x.type == "BSDF_PRINCIPLED")
    g = N.new("ShaderNodeNewGeometry")
    st = math_(nt, "MULTIPLY", g.outputs["Position"], (1.0, 1.0, 0.11))
    w = N.new("ShaderNodeTexNoise")
    w.inputs["Scale"].default_value = 9.0
    L.new(g.outputs["Position"], w.inputs["Vector"])
    st = math_(nt, "ADD", st, math_(nt, "MULTIPLY", w.outputs["Color"], (0.085, 0.085, 0.03)))
    v = N.new("ShaderNodeTexVoronoi")
    v.feature = "DISTANCE_TO_EDGE"
    v.inputs["Scale"].default_value = 34.0
    L.new(st, v.inputs["Vector"])
    sz = N.new("ShaderNodeSeparateXYZ")
    L.new(g.outputs["Position"], sz.inputs[0])
    old = val(
        nt,
        "MINIMUM",
        val(nt, "MAXIMUM", val(nt, "MULTIPLY", val(nt, "SUBTRACT", 2.1, sz.outputs[2]), 1.3), 0.16),
        1.0,
    )
    cr = val(
        nt,
        "SUBTRACT",
        1.0,
        val(
            nt,
            "MULTIPLY",
            val(
                nt, "SUBTRACT", 1.0, val(nt, "MINIMUM", val(nt, "MULTIPLY", v.outputs["Distance"], 7.0), 1.0)
            ),
            old,
        ),
    )
    v2 = N.new("ShaderNodeTexVoronoi")
    v2.feature = "DISTANCE_TO_EDGE"
    v2.inputs["Scale"].default_value = 95.0
    L.new(st, v2.inputs["Vector"])
    c2 = val(nt, "MINIMUM", val(nt, "MULTIPLY", v2.outputs["Distance"], 6.0), 1.0)
    fine = speck(nt, 260.0, 4.0, st)
    h = val(
        nt,
        "ADD",
        val(nt, "ADD", val(nt, "MULTIPLY", cr, 0.0060), val(nt, "MULTIPLY", c2, 0.0018)),
        val(nt, "MULTIPLY", fine, 0.0030),
    )
    u = N.new("ShaderNodeBump")
    u.inputs["Distance"].default_value = 1.0
    u.inputs["Strength"].default_value = 1.0
    L.new(h, u.inputs["Height"])
    if b.inputs["Normal"].links:
        L.new(b.inputs["Normal"].links[0].from_socket, u.inputs["Normal"])
    L.new(u.outputs[0], b.inputs["Normal"])
    r = N.new("ShaderNodeValToRGB")
    e = r.color_ramp.elements
    e[0].position = 0.44
    e[0].color = (0.030, 0.024, 0.018, 1)
    e[1].position = 0.56
    e[1].color = (0.27, 0.235, 0.195, 1)
    k = e.new(0.50)
    k.color = (0.135, 0.112, 0.088, 1)
    L.new(g.outputs["Pointiness"], r.inputs[0])
    x = N.new("ShaderNodeMix")
    x.data_type = "RGBA"
    x.blend_type = "MULTIPLY"
    x.inputs[0].default_value = 1
    L.new(r.outputs[0], x.inputs[6])
    q = N.new("ShaderNodeCombineColor")
    t = val(
        nt,
        "ADD",
        0.58,
        val(
            nt,
            "MULTIPLY",
            val(nt, "MULTIPLY", cr, val(nt, "ADD", 0.55, val(nt, "MULTIPLY", fine, 0.9))),
            0.50,
        ),
    )
    [L.new(t, q.inputs[i]) for i in range(3)]
    L.new(q.outputs[0], x.inputs[7])
    f = x.outputs[2]
    for sc, lo, hi, c in (
        (5.5, 0.60, 0.68, (0.30, 0.31, 0.25, 1)),
        (17.0, 0.66, 0.72, (0.42, 0.36, 0.10, 1)),
    ):
        z = N.new("ShaderNodeMapRange")
        z.inputs[1].default_value = lo
        z.inputs[2].default_value = hi
        z.inputs[4].default_value = 0.55
        L.new(speck(nt, sc, 5.0), z.inputs[0])
        y = N.new("ShaderNodeMix")
        y.data_type = "RGBA"
        y.inputs[7].default_value = c
        L.new(val(nt, "MULTIPLY", z.outputs[0], cr), y.inputs[0])
        L.new(f, y.inputs[6])
        f = y.outputs[2]
    L.new(f, b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.93
    for l in list(b.inputs["Roughness"].links):
        L.remove(l)


def scanbark():
    """The olive's bark from a scan of real furrowed bark (Poly Haven bark_willow_02, CC0), greyed toward olive, blended over two offsets so no patch repeats."""
    o = bpy.data.objects["olive_wood"]
    m = bpy.data.materials.new("bark_scan")
    m.use_nodes = True
    o.data.materials[0] = m
    nt = m.node_tree
    N = nt.nodes
    L = nt.links
    b = N["Principled BSDF"]
    g = N.new("ShaderNodeUVMap")
    g.uv_map = "UVMap"
    geo = N.new("ShaderNodeNewGeometry")
    wob = math_(nt, "MULTIPLY", math_(nt, "SUBTRACT", noise3(nt, 1.5), (0.5, 0.5, 0.5)), (0.12, 0.08, 0.0))

    def uv(sx, sy, ox, oy):
        return math_(
            nt,
            "ADD",
            math_(nt, "ADD", math_(nt, "MULTIPLY", g.outputs[0], (sx, sy, 0.0)), wob),
            (ox, oy, 0.0),
        )

    U = (uv(0.80, 0.66, 0.0, 0.0), uv(0.93, 0.74, 0.37, 0.61))
    k = val(
        nt,
        "MINIMUM",
        val(
            nt,
            "MAXIMUM",
            val(nt, "ADD", val(nt, "MULTIPLY", val(nt, "SUBTRACT", speck(nt, 1.7, 2.0), 0.5), 9.0), 0.5),
            0.0,
        ),
        1.0,
    )

    def im(n, srgb):
        o_ = []
        for u in U:
            t = N.new("ShaderNodeTexImage")
            t.image = bpy.data.images.load((ROOT + "/build/scans/bark/") + n + ".jpg", check_existing=True)
            t.image.colorspace_settings.name = "sRGB" if srgb else "Non-Color"
            t.interpolation = "Cubic"
            L.new(u, t.inputs[0])
            o_.append(t.outputs[0])
        x = N.new("ShaderNodeMix")
        x.data_type = "RGBA"
        L.new(k, x.inputs[0])
        L.new(o_[0], x.inputs[6])
        L.new(o_[1], x.inputs[7])
        return x.outputs[2]

    h = N.new("ShaderNodeHueSaturation")
    h.inputs["Saturation"].default_value = 0.66
    h.inputs["Value"].default_value = 1.02
    L.new(im("Diffuse", True), h.inputs["Color"])
    c = h.outputs[0]
    for sc, lo, hi, col, a in (
        (4.5, 0.58, 0.68, (0.36, 0.37, 0.31, 1), 0.42),
        (14.0, 0.67, 0.73, (0.40, 0.33, 0.10, 1), 0.35),
    ):
        z = N.new("ShaderNodeMapRange")
        z.inputs[1].default_value = lo
        z.inputs[2].default_value = hi
        z.inputs[4].default_value = a
        L.new(speck(nt, sc, 5.0), z.inputs[0])
        y = N.new("ShaderNodeMix")
        y.data_type = "RGBA"
        y.inputs[7].default_value = col
        L.new(z.outputs[0], y.inputs[0])
        L.new(c, y.inputs[6])
        c = y.outputs[2]
    # old bark breaks across the grain into plates; the cracks between them are deep, dark and never line up from one ridge to the next
    q = math_(
        nt,
        "ADD",
        math_(nt, "MULTIPLY", g.outputs[0], (36.0, 7.0, 1.0)),
        math_(nt, "MULTIPLY", math_(nt, "SUBTRACT", noise3(nt, 9.0), (0.5, 0.5, 0.5)), (4.2, 2.6, 0.0)),
    )
    vo = N.new("ShaderNodeTexVoronoi")
    vo.feature = "DISTANCE_TO_EDGE"
    vo.inputs["Scale"].default_value = 1.0
    L.new(q, vo.inputs["Vector"])
    crack = val(
        nt,
        "MULTIPLY",
        val(nt, "SUBTRACT", 1.0, ramp(nt, vo.outputs["Distance"], 0.0, 0.16)),
        val(nt, "MULTIPLY", ramp(nt, speck(nt, 3.1, 3.0), 0.38, 0.80), 0.6),
    )
    c = tint(nt, c, val(nt, "MULTIPLY", crack, 0.72), (0.24, 0.20, 0.17))
    L.new(c, b.inputs["Base Color"])
    d = N.new("ShaderNodeSeparateColor")
    L.new(im("Displacement", False), d.inputs[0])
    u = N.new("ShaderNodeBump")
    u.inputs["Distance"].default_value = 1.0
    u.inputs["Strength"].default_value = 1.0
    L.new(
        val(nt, "SUBTRACT", val(nt, "MULTIPLY", d.outputs[0], 0.017), val(nt, "MULTIPLY", crack, 0.006)),
        u.inputs["Height"],
    )
    L.new(u.outputs[0], b.inputs["Normal"])
    b.inputs["Roughness"].default_value = 0.9
    b.inputs["Specular IOR Level"].default_value = 0.3


def noise3(nt, sc):
    g = nt.nodes.new("ShaderNodeNewGeometry")
    t = nt.nodes.new("ShaderNodeTexNoise")
    t.inputs["Scale"].default_value = sc
    nt.links.new(g.outputs["Position"], t.inputs["Vector"])
    return t.outputs["Color"]


def canopy():
    """A second growth of the olive's own leaf shoots, kept in clumps, so the crown closes up in places and stays open in others."""
    from mathutils import noise as mn

    src = bpy.data.objects["olive_leaves"]
    me = src.data
    n = len(me.vertices)
    co = np.empty(n * 3, np.float32)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    f = [p_.vertices[:] for p_ in me.polygons]
    first = np.array([q[0] for q in f])
    key = (co[first] / 0.16).round().astype(int)
    cell = {}
    keep = []
    for i, k in enumerate(map(tuple, key)):
        if k not in cell:
            cell[k] = mn.noise(Vector(k) * 0.36) + 0.35 * mn.noise(Vector(k) * 1.1) > -0.06
        if cell[k] and co[first[i], 2] > 2.45:
            keep.append(f[i])  # nothing hangs into the walking height
    mid = (co.min(0) + co.max(0)) / 2
    a = 0.16
    R = np.array([[math.cos(a), -math.sin(a), 0], [math.sin(a), math.cos(a), 0], [0, 0, 1]])
    c2 = (co - mid) @ R.T * np.array([0.97, 0.97, 0.985]) + mid + np.array([0.02, -0.03, 0.05])
    used = np.unique(np.concatenate([np.array(q) for q in keep]))
    new = np.full(n, -1)
    new[used] = np.arange(len(used))
    m = bpy.data.meshes.new("olive_leaves2")
    m.from_pydata(c2[used].tolist(), [], [tuple(int(new[v]) for v in q) for q in keep])
    t = np.empty(n * 4, np.float32)
    me.color_attributes["tint"].data.foreach_get("color", t)
    q = m.color_attributes.new("tint", "FLOAT_COLOR", "POINT")
    q.data.foreach_set(
        "color", (t.reshape(-1, 4)[used] * np.array([0.92, 0.97, 0.95, 1], np.float32)).ravel()
    )
    m.polygons.foreach_set("use_smooth", np.ones(len(m.polygons), bool))
    m.materials.append(me.materials[0])
    bpy.data.collections["olive"].objects.link(bpy.data.objects.new("olive_leaves2", m))
    print("canopy", len(keep), "of", len(f), flush=True)


SCAN = (
    os.environ.get("OLIVE") == "scan"
)  # tried in round 17: judges liked its trunk but not its branch joints, so the grown olive is the default


def whips():
    """Long bare shoots as even as cable, close enough to be seen for what they are, are pruned with the leaves they carry."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    from scipy.spatial import cKDTree

    eye = np.array(P(-1.95, 1.64, -4.45))
    o = bpy.data.objects["olive_wood"]
    me = o.data
    n = len(me.vertices)
    co = np.empty(n * 3, np.float32)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    e = np.empty(len(me.edges) * 2, np.int32)
    me.edges.foreach_get("vertices", e)
    e = e.reshape(-1, 2)
    lab = connected_components(
        coo_matrix((np.ones(len(e), np.int8), (e[:, 0], e[:, 1])), (n, n)), directed=False
    )[1]
    order = np.argsort(lab, kind="stable")
    cut = np.r_[0, np.nonzero(np.diff(lab[order]))[0] + 1, n]
    kill = np.zeros(n, bool)
    gone = []
    for a, b in zip(cut[:-1], cut[1:]):
        i = order[a:b]
        v = co[i]
        size = np.linalg.norm(np.ptp(v, axis=0))
        if len(i) < 6000 and size > 0.80 and np.linalg.norm(v - eye, axis=1).min() < 1.7:
            kill[i] = True
            gone.append(round(float(size), 2))
    print("whips", len(gone), sorted(gone)[-12:], "components", len(cut) - 1, flush=True)
    if not gone:
        return
    kd = cKDTree(co[kill])
    keep = cKDTree(co[~kill])
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.verts.ensure_lookup_table()
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if kill[v.index]], context="VERTS")
    bm.to_mesh(me)
    bm.free()
    for l in [q for q in bpy.data.objects if q.name.split(".")[0] in ("olive_leaves", "olive_leaves2")]:
        m = l.data
        k = len(m.vertices)
        c = np.empty(k * 3, np.float32)
        m.vertices.foreach_get("co", c)
        c = c.reshape(-1, 3)
        e = np.empty(len(m.edges) * 2, np.int32)
        m.edges.foreach_get("vertices", e)
        e = e.reshape(-1, 2)
        lb = connected_components(
            coo_matrix((np.ones(len(e), np.int8), (e[:, 0], e[:, 1])), (k, k)), directed=False
        )[1]
        d0 = np.full(lb.max() + 1, 9.0)
        d1 = d0.copy()
        np.minimum.at(d0, lb, kd.query(c, distance_upper_bound=0.2)[0].clip(0, 9))
        np.minimum.at(d1, lb, keep.query(c, distance_upper_bound=0.2)[0].clip(0, 9))
        bad = ((d0 < 0.03) & (d1 > d0))[lb]
        bm = bmesh.new()
        bm.from_mesh(m)
        bm.verts.ensure_lookup_table()
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if bad[v.index]], context="VERTS")
        bm.to_mesh(m)
        bm.free()
        print("whip leaves", l.name, int(bad.sum()), flush=True)


def olivescan():
    """The olive on a scanned old trunk (Poly Haven island_tree_01, CC0): real flutes, scars and root flare. Its broad leaves are drawn in to an olive's narrow ones, silvered underneath, and grown twice over."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    from garden import lawnH

    k = "island_tree_01"
    with bpy.data.libraries.load(B + f"models/{k}/{k}.blend") as (s, d):
        d.objects = [k + "_LOD0"]
    src = d.objects[0]
    C = bpy.data.collections["olive"]
    eye = np.array(P(-1.95, 1.64, -4.45))
    for o in list(C.objects):
        if o.name.split(".")[0] in ("olive_wood", "olive_leaves", "olive_leaves2"):
            bpy.data.objects.remove(o)
    M = (
        Matrix.Translation(P(-3.42, lawnH(-3.3, -5.2) - 0.13, -5.25))
        @ Matrix.Rotation(math.radians(float(os.environ.get("OLROT", "345"))), 4, "Z")
        @ Matrix.Scale(1.04, 4)
    )
    MN = np.array(M)
    parts = []
    for mi, name in ((0, "olive_wood"), (1, "olive_leaves"), (2, "olive_wood_twigs")):
        me = src.data.copy()
        bm = bmesh.new()
        bm.from_mesh(me)
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.material_index != mi], context="FACES")
        if mi == 0:  # one bare low whip is pruned back to the trunk
            bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=1e-5)
            bmesh.ops.delete(
                bm,
                geom=[
                    v
                    for v in bm.verts
                    if (v.co.x > 0.165 and 0.9 < v.co.z < 1.2) or (v.co.x > 0.30 and 1.1 < v.co.z < 1.72)
                ],
                context="VERTS",
            )
            bmesh.ops.holes_fill(
                bm,
                edges=[
                    e for e in bm.edges if e.is_boundary and e.verts[0].co.z > 0.8 and e.verts[0].co.z < 1.8
                ],
                sides=0,
            )
        bm.to_mesh(me)
        bm.free()
        mt = me.materials[mi].copy()
        mt.name = {0: "olive_bark", 1: "olive_leaf", 2: "olive_twig"}[mi]
        me.materials.clear()
        me.materials.append(mt)
        me.polygons.foreach_set("material_index", np.zeros(len(me.polygons), np.int32))
        me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), bool))
        o = bpy.data.objects.new(name, me)
        C.objects.link(o)
        parts.append(o)
    bpy.data.objects.remove(src)
    wood, lf, tw = parts

    def comps(me):
        n = len(me.vertices)
        e = np.empty(len(me.edges) * 2, np.int32)
        me.edges.foreach_get("vertices", e)
        e = e.reshape(-1, 2)
        co = np.empty(n * 3, np.float32)
        me.vertices.foreach_get("co", co)
        return (
            co.reshape(-1, 3).astype(float),
            connected_components(
                coo_matrix((np.ones(len(e), np.int8), (e[:, 0], e[:, 1])), (n, n)), directed=False
            )[1],
        )

    def prune(
        o, near, low
    ):  # nothing in front of the lens, nothing hanging into the walking height on the lawn side
        me = o.data
        co, lab = comps(me)
        w = co @ np.array(o.matrix_world)[:3, :3].T + np.array(o.matrix_world)[:3, 3]
        way = np.array([(-1.9, 1.0), (-1.9, 1.9), (-1.75, 3.55), (-1.95, 4.4), (-1.0, 4.9), (-0.6, 5.0)])
        h = np.min(
            [
                np.linalg.norm(
                    w[:, :2]
                    - (
                        p0
                        + np.clip(((w[:, :2] - p0) @ (p1 - p0)) / ((p1 - p0) @ (p1 - p0)), 0, 1)[:, None]
                        * (p1 - p0)
                    ),
                    axis=1,
                )
                for p0, p1 in zip(way[:-1], way[1:])
            ],
            0,
        )
        bad = (np.linalg.norm(w - eye, axis=1) < near) | ((w[:, 2] < low) & (h < 0.62)) | (w[:, 2] < 1.72)
        kill = np.zeros(lab.max() + 1, bool)
        kill[lab[bad]] = True
        kill = kill[lab]
        bm = bmesh.new()
        bm.from_mesh(me)
        bm.verts.ensure_lookup_table()
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if kill[v.index]], context="VERTS")
        bm.to_mesh(me)
        bm.free()
        print("prune", o.name, int(kill.sum()), "of", len(kill), flush=True)

    me = lf.data
    co, lab = comps(me)
    K = lab.max() + 1
    cnt = np.bincount(lab)[:, None]
    mid = np.stack([np.bincount(lab, co[:, i]) for i in range(3)], 1) / cnt
    q = co - mid[lab]
    cov = np.stack([np.bincount(lab, q[:, i] * q[:, j]) for i in range(3) for j in range(3)], 1).reshape(
        -1, 3, 3
    )
    _, ev = np.linalg.eigh(cov)
    g = np.random.default_rng(5)
    W = ev[:, :, 1]
    A = ev[:, :, 2]
    Nn = ev[:, :, 0]
    a = (q * A[lab]).sum(1)
    b = (q * W[lab]).sum(1)
    c = (q * Nn[lab]).sum(1)
    sz = g.uniform(0.62, 1.0, K)
    wd = (sz * g.uniform(0.42, 0.60, K))[lab]
    ln = (sz * g.uniform(0.88, 1.12, K))[lab]
    bend = g.normal(0, 5.5, K)[lab]
    co = (
        mid[lab]
        + A[lab] * (a * ln)[:, None]
        + W[lab] * (b * wd)[:, None]
        + Nn[lab] * (c + bend * a * a)[:, None]
    )
    me.vertices.foreach_set("co", co.astype(np.float32).ravel())
    t = me.attributes.new("lfr", "FLOAT", "POINT")
    t.data.foreach_set("value", g.random(K)[lab].astype(np.float32))
    me.update()
    from scipy.spatial import cKDTree

    # the wood: limbs that the scan cut square are drawn out thin, and the foot runs out into roots that dive under the turf
    from scipy.sparse.csgraph import dijkstra

    me = wood.data
    n = len(me.vertices)
    wv = np.empty(n * 3, np.float32)
    me.vertices.foreach_get("co", wv)
    wv = wv.reshape(-1, 3).astype(float)
    kd = cKDTree(wv)
    e = np.empty(len(me.edges) * 2, np.int32)
    me.edges.foreach_get("vertices", e)
    e = e.reshape(-1, 2)
    D = dijkstra(
        coo_matrix((np.linalg.norm(wv[e[:, 0]] - wv[e[:, 1]], axis=1) + 1e-6, (e[:, 0], e[:, 1])), (n, n)),
        directed=False,
        indices=np.nonzero(wv[:, 2] < 0.1)[0],
        min_only=True,
    )
    new = (
        wv.copy()
    )  # distance along the wood from the ground finds each cut end; the last half metre narrows to a finger
    for tip in (
        (0.35, -1.24, 3.15),
        (-0.87, -0.12, 2.3),
        (-0.14, 0.62, 2.05),
        (-0.61, 0.02, 3.0),
        (0.09, 0.56, 3.2),
        (-1.42, 1.11, 2.47),
        (-0.02, 1.45, 3.4),
        (0.75, 1.7, 3.54),
        (1.71, -0.08, 2.64),
        (-0.42, -1.08, 3.11),
        (-0.4, 1.02, 2.28),
    ):
        t0 = kd.query(tip)[1]
        I = np.array(kd.query_ball_point(wv[t0], 0.62))
        I = I[(D[I] > D[t0] - 0.55) & np.isfinite(D[I])]
        for v_ in I:
            q = I[np.abs(D[I] - D[v_]) < 0.05]
            c_ = wv[q].mean(0)
            new[v_] = c_ + (wv[v_] - c_) * (0.16 + 0.84 * min(max(D[t0] - D[v_], 0.0) / 0.55, 1.0) ** 0.8)
    dr = np.array([0.985, 0.15, 0.05])
    near = np.linalg.norm(wv - np.array([0.165, 0.77, 1.03]), axis=1) < 0.17
    ex = np.clip((new[near] - np.array([0.085, 0.77, 1.03])) @ dr, 0, 1)
    new[near] -= dr * (ex * 0.88)[:, None]
    wv = new  # the pruned whip heals to a knot
    foot = np.array([0.06, 0.12])
    rel = wv[:, :2] - foot
    an = np.arctan2(rel[:, 1], rel[:, 0])
    h = np.clip(1 - wv[:, 2] / 0.42, 0, 1) ** 2
    lobe = np.zeros(n)
    for a0, wd_, ln_ in (
        (0.35, 0.30, 1.0),
        (1.55, 0.24, 0.65),
        (2.55, 0.34, 0.95),
        (3.75, 0.26, 0.80),
        (4.60, 0.32, 1.10),
        (5.55, 0.22, 0.60),
    ):
        lobe = np.maximum(
            lobe, ln_ * np.exp(-(((an - a0 + math.pi) % (2 * math.pi) - math.pi) ** 2) / (2 * wd_ * wd_))
        )
    k = 1 + h * (1.15 * lobe - 0.24)
    wv[:, :2] = foot + rel * k[:, None]
    wv[:, 2] -= h * np.clip(np.linalg.norm(wv[:, :2] - foot, axis=1) - 0.42, 0, 1) * 0.42
    me.vertices.foreach_set("co", wv.astype(np.float32).ravel())
    me.update()
    nrm = np.empty(n * 3, np.float32)
    me.vertices.foreach_get("normal", nrm)
    nrm = nrm.reshape(-1, 3)
    kd = cKDTree(wv)
    # the branches: every one thick enough to see is turned at its base into the wood it stands on, and swells there into a collar
    me = tw.data
    co, lab = comps(me)
    order = np.argsort(lab, kind="stable")
    cut = np.r_[0, np.nonzero(np.diff(lab[order]))[0] + 1, len(lab)]
    big = np.zeros(lab.max() + 1, bool)
    joined = 0
    for a, b in zip(cut[:-1], cut[1:]):
        i = order[a:b]
        v = co[i]
        c = v.mean(0)
        if np.ptp(v, axis=0).max() < 0.22:
            continue
        big[lab[i[0]]] = True
        ax = np.linalg.svd(v - c, full_matrices=False)[2][0]
        t = (v - c) @ ax
        L_ = np.ptp(t)
        ends = []
        for sg in (1, -1):
            e = v[(t * sg) > (t * sg).max() - 0.04 * L_]
            ec = e.mean(0)
            ends.append((np.linalg.norm(e - ec, axis=1).max(), ec))
        dd = [kd.query(e[1]) for e in ends]
        j = 0 if dd[0][0] < dd[1][0] else 1
        rad, ec = ends[j]
        dist, wi = dd[j]
        if dist > 0.45:
            continue
        to = wv[wi] - nrm[wi] * (0.35 * rad + 0.012) - ec
        q = np.linalg.norm(v - ec, axis=1)
        v = v + to * np.exp(-((q / (0.16 + 2.2 * dist)) ** 2))[:, None]
        ec = ec + to
        s_ = np.linalg.norm(v - ec, axis=1)
        ctr = ec + ((v - ec) @ (ax * (1 if j == 1 else -1)))[:, None] * (ax * (1 if j == 1 else -1))
        co[i] = (
            v + (v - ctr) * (1.0 * np.exp(-((s_ / (1.6 * rad + 0.02)) ** 2)))[:, None] * (s_ < 0.4)[:, None]
        )
        joined += 1
    me.vertices.foreach_set("co", co.astype(np.float32).ravel())
    me.update()
    print("branches joined", joined, "of", int(big.sum()), flush=True)
    for o in parts:
        o.matrix_world = M
    T2 = (
        Matrix.Translation(P(-3.42, 0, -5.25))
        @ Matrix.Rotation(0.23, 4, "Z")
        @ Matrix.Scale(0.965, 4)
        @ Matrix.Translation(-P(-3.42, 0, -5.25))
    )
    more = []
    for o, n in ((lf, "olive_leaves2"), (tw, "olive_wood_twigs2")):
        d_ = bpy.data.objects.new(n, o.data.copy())
        C.objects.link(d_)
        if o is tw:  # the second growth brings only fine twigs: a second set of boughs would hang in the air
            kill = big[lab]
            bm = bmesh.new()
            bm.from_mesh(d_.data)
            bm.verts.ensure_lookup_table()
            bmesh.ops.delete(bm, geom=[v for v in bm.verts if kill[v.index]], context="VERTS")
            bm.to_mesh(d_.data)
            bm.free()
        d_.matrix_world = Matrix.Translation((0.02, -0.03, 0.10)) @ T2 @ M
        more.append(d_)
    bpy.context.view_layer.update()
    w, _ = comps(wood.data)
    w = w @ np.array(M)[:3, :3].T + np.array(M)[:3, 3]
    print("wood to eye", np.linalg.norm(w - eye, axis=1).min().round(2), flush=True)
    for o in (lf, more[0]):
        prune(o, 0.80, 2.0)
    for o in (tw, more[1]):
        prune(o, 0.70, 2.0)
    # bark at 4k, lightly greyed; leaves grey-green above, silver below, a few turning
    tx = B + f"models/{k}/textures/{k}_"
    nt = wood.data.materials[0].node_tree
    for n in nt.nodes:
        if n.type == "TEX_IMAGE":
            key = "diff" if "diff" in n.image.name else "rough" if "rough" in n.image.name else "nor_gl"
            f = [p for p in (tx + key + "_4k" + e for e in (".jpg", ".png", ".exr")) if os.path.exists(p)]
            if f:
                cs = n.image.colorspace_settings.name
                n.image = bpy.data.images.load(f[0], check_existing=True)
                n.image.colorspace_settings.name = cs
                n.interpolation = "Cubic"
            else:
                print("no 4k", key, flush=True)

    def grade(nt, fn):
        for n in [n for n in nt.nodes if n.type == "TEX_IMAGE" and "diff" in n.image.name]:
            to = [l.to_socket for l in n.outputs[0].links]
            o = fn(nt, n.outputs[0])
            for t in to:
                nt.links.new(o, t)

    def hs(nt, c, h, s, v):
        q = nt.nodes.new("ShaderNodeHueSaturation")
        q.inputs["Hue"].default_value = h
        q.inputs["Saturation"].default_value = s
        if isinstance(v, (int, float)):
            q.inputs["Value"].default_value = v
        else:
            nt.links.new(v, q.inputs["Value"])
        nt.links.new(c, q.inputs["Color"])
        return q.outputs[0]

    def mix(nt, f, a, b, mode="MIX"):
        q = nt.nodes.new("ShaderNodeMix")
        q.data_type = "RGBA"
        q.blend_type = mode
        for v, i in ((f, 0), (a, 6), (b, 7)):
            if isinstance(v, (tuple, float, int)):
                q.inputs[i].default_value = v
            else:
                nt.links.new(v, q.inputs[i])
        return q.outputs[2]

    grade(nt, lambda nt, c: mix(nt, 1.0, hs(nt, c, 0.5, 0.72, 1.30), (1.10, 1.0, 0.84, 1), "MULTIPLY"))
    grade(
        tw.data.materials[0].node_tree,
        lambda nt, c: mix(nt, 1.0, hs(nt, c, 0.5, 0.62, 1.25), (1.10, 1.0, 0.84, 1), "MULTIPLY"),
    )

    def leafc(nt, c):
        r = nt.nodes.new("ShaderNodeAttribute")
        r.attribute_name = "lfr"
        r = r.outputs["Fac"]
        back = nt.nodes.new("ShaderNodeNewGeometry").outputs["Backfacing"]
        v = val(nt, "ADD", 0.85, val(nt, "MULTIPLY", r, 0.75))
        top = hs(nt, c, 0.525, 0.62, v)
        top = mix(nt, 0.18, top, (0.105, 0.125, 0.085, 1))
        und = mix(nt, 0.55, top, (0.27, 0.30, 0.23, 1))
        q = mix(nt, back, top, und)
        old = val(nt, "GREATER_THAN", r, 0.988)
        return mix(nt, old, q, (0.20, 0.165, 0.06, 1))

    grade(lf.data.materials[0].node_tree, leafc)
    more[0].data.materials[0] = lf.data.materials[0]
    more[1].data.materials[0] = tw.data.materials[0]
    print("olivescan", K, flush=True)


def rootsoil():
    """Bare, slightly mounded ground round the olive's trunk with a ragged edge."""
    rg = np.random.default_rng(3)
    n = 96
    R_ = 14
    V = []
    F_ = []
    from garden import lawnH

    for j in range(R_ + 1):
        for i in range(n):
            a = 6.2832 * i / n
            e = (
                (0.74 if SCAN else 0.47)
                + 0.12 * math.sin(2 * a + 1)
                + 0.06 * math.sin(3 * a)
                + 0.03 * math.sin(7 * a)
                + 0.012 * math.sin(17 * a + 2)
            )
            q = e * j / R_
            X, Z = -3.3 + q * math.cos(a), -5.2 + q * math.sin(a) * 0.9
            V.append(
                tuple(
                    P(
                        X,
                        lawnH(X, Z) + 0.034 * (1 - (j / R_) ** 1.5) - 0.006 + rg.normal(0, 0.0016) * (j > 0),
                        Z,
                    )
                )
            )
    F_ = [
        (j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i)
        for j in range(R_)
        for i in range(n)
    ]
    me = bpy.data.meshes.new("rootsoil")
    me.from_pydata(V, [], F_)
    uv = me.uv_layers.new(name="UVMap")
    idx = [l.vertex_index for l in me.loops]
    uv.data.foreach_set("uv", np.array([V[i][:2] for i in idx], np.float32).ravel())
    c = me.color_attributes.new("tint", "FLOAT_COLOR", "POINT")
    c.data.foreach_set("color", np.tile(np.array([0.075, 0.052, 0.034, 1], np.float32), len(V)))
    m = bpy.data.materials.new("rootsoil")
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    k = nt.nodes.new("ShaderNodeValToRGB")
    k.color_ramp.elements[0].position = 0.3
    k.color_ramp.elements[0].color = (0.022, 0.014, 0.009, 1)
    k.color_ramp.elements[1].position = 0.75
    k.color_ramp.elements[1].color = (0.105, 0.072, 0.046, 1)
    nt.links.new(speck(nt, 38.0, 8.0), k.inputs[0])
    nt.links.new(k.outputs[0], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 1
    b.inputs["Specular IOR Level"].default_value = 0.1
    u = nt.nodes.new("ShaderNodeBump")
    u.inputs["Distance"].default_value = 0.02
    nt.links.new(speck(nt, 55.0, 8.0), u.inputs["Height"])
    nt.links.new(u.outputs[0], b.inputs["Normal"])
    me.materials.append(m)
    bpy.data.collections["exterior"].objects.link(bpy.data.objects.new("rootsoil", me))
    litter(
        "lv_rootleaf",
        [(x, lawnH(x, z) + 0.030, z) for x, z in zip(rg.normal(-3.3, 0.42, 420), rg.normal(-5.2, 0.38, 420))],
        9,
    )


def bez(q, n=8):
    C = []
    for i in range(len(q) - 1):
        a, b, c, d = [np.array(q[k], float) for k in (max(i - 1, 0), i, i + 1, min(i + 2, len(q) - 1))]
        for t in np.arange(0, 1, 1 / n):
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
    return C + [tuple(q[-1])]


def stain(name, at, r0, r1, col, alpha, seed):
    """A dried ring on a surface: an uneven annulus a fraction of a millimetre above it."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*col, 1)
    b.inputs["Roughness"].default_value = 0.35
    b.inputs["Alpha"].default_value = alpha
    g = np.random.default_rng(seed)
    n = 160
    w = np.convolve(np.r_[g.normal(size=n)] * 1.0, np.ones(9) / 9, "same")
    V = []
    for i in range(n):
        a = 6.2832 * i / n
        k = max(0.12, 0.62 + 1.1 * w[i])
        V += [
            tuple(
                P(
                    at[0] + (r1 - (r1 - r0) * k) * math.cos(a),
                    at[1],
                    at[2] + (r1 - (r1 - r0) * k) * math.sin(a),
                )
            ),
            tuple(P(at[0] + r1 * math.cos(a), at[1], at[2] + r1 * math.sin(a))),
        ]
    me = bpy.data.meshes.new(name)
    me.from_pydata(
        V, [], [(2 * i, 2 * i + 1, (2 * i + 3) % (2 * n), (2 * i + 2) % (2 * n)) for i in range(n)]
    )
    me.materials.append(m)
    o = bpy.data.objects.new(name, me)
    o.visible_shadow = False
    bpy.data.collections["interior"].objects.link(o)


def lived():
    """Traces of the people who live here. Restrained: a fairly tidy household on an ordinary afternoon."""
    from house import append

    R = random.Random(77)
    T0 = 0.3602
    a = append("rubber_boots", (4.36, 0, 0.40), 2.75, 1.0, only="rubber_boots_l_LOD0", name="lv_boot")
    b = append("rubber_boots", (4.52, 0, 0.47), 3.25, 1.0, only="rubber_boots_r_LOD0", name="lv_boot")
    append("watering_can_metal_01", (4.60, 0, 1.12), 0.55, 1.0, name="lv_can")
    append("fishermans_hat", (2.62, 0.9202, 4.22), 0.7, 1.0, name="lv_hat")
    append("garden_gloves_01", (4.33, 0, 1.02), 1.9, 0.9, name="lv_gloves")
    append("wicker_basket_02", (5.22, 0, 2.09), 0.4, 1.75, only="wicker_basket_02_base", name="lv_basket")
    append("binder_notebook", (3.50, 0.9202, 4.30), 2.95, 1.0, only="binder_notebook", name="lv_book")
    append(
        "tea_set_01", (2.80, 0.9202, 4.62), 1.0, 1.0, only="tea_set_01_saucer_circular_04", name="lv_saucer"
    )
    append("tea_set_01", (2.805, 0.9275, 4.622), 2.2, 0.78, only="tea_set_01_cup_small_01", name="lv_cup")
    for x, z, y in ((2.63, 6.62, 0.90), (2.73, 6.70, 0.90)):
        append("food_apple_01", (x, y, z), R.uniform(0, 6), 0.82, name="lv_apple")
    m = bpy.data.materials.new("rubber_olive")
    m.use_nodes = True
    q = m.node_tree.nodes["Principled BSDF"]
    q.inputs["Base Color"].default_value = (0.045, 0.055, 0.034, 1)
    q.inputs["Roughness"].default_value = 0.42
    for o in bpy.data.objects:
        if o.name.startswith("lv_boot"):
            o.data.materials.clear()
            o.data.materials.append(m)
    # coffee table: phone face down, a curled receipt, rings from the mug, crumbs
    box(
        "lv_phone",
        (-1.055, T0, 3.17),
        (-0.983, T0 + 0.0082, 3.318),
        "black_glass",
        bev=0.0035,
        seg=3,
        yaw=-0.35,
    )
    grid(
        "lv_receipt",
        14,
        40,
        lambda u, v: (
            -0.86 + 0.058 * (u - 0.5) * math.cos(0.5) - (v - 0.5) * 0.15 * math.sin(0.5),
            T0 + 0.0006 + 0.020 * max(0, v - 0.62) ** 1.5 * 4 + 0.010 * max(0, 0.22 - v) ** 1.3 * 4,
            2.83 + 0.058 * (u - 0.5) * math.sin(0.5) + (v - 0.5) * 0.15 * math.cos(0.5),
        ),
        lambda u, v: (u, v),
        "paper",
        "interior",
    )
    stain("ring1", (-0.745, T0 + 0.0002, 2.985), 0.0335, 0.0372, (0.05, 0.022, 0.010), 0.42, 1)
    stain("ring2", (-0.800, T0 + 0.0002, 3.045), 0.0345, 0.0370, (0.06, 0.03, 0.015), 0.26, 2)
    for i in range(16):
        lathe(
            "crumb",
            [(0, 0.0011), (0.0009, 0.0009), (0.0013, 0.0004), (0.0008, 0), (0, 0)],
            (R.gauss(-0.92, 0.05), T0, R.gauss(2.97, 0.04)),
            "twig_dry",
            n=6,
        ).scale = (1, 1, 1)
    # phone charger left trailing from the power point, lamp switch cord
    tube(
        "lv_cable",
        bez(
            [
                (5.485, 0.275, 1.158),
                (5.44, 0.27, 1.16),
                (5.40, 0.12, 1.20),
                (5.34, 0.0035, 1.30),
                (5.16, 0.0032, 1.42),
                (5.02, 0.0032, 1.32),
                (4.90, 0.0032, 1.46),
                (4.96, 0.0032, 1.66),
                (4.80, 0.0032, 1.78),
            ],
            10,
        ),
        0.0017,
        "plastic_white",
        n=8,
    )
    box("lv_plug", (5.440, 0.255, 1.138), (5.491, 0.297, 1.178), "plastic_white", bev=0.004)
    box("lv_usb", (4.785, 0.001, 1.776), (4.800, 0.0085, 1.800), "plastic_white", bev=0.0015, yaw=0.6)
    # nothing hangs dead straight, stools are left as people got off them
    for pre, an in (("frame", "x"), ("print", "x")):
        for o in [o for o in bpy.data.objects if o.name.split(".")[0] == pre]:
            c = P(5.5, 1.93, 5.30)
            o.matrix_world = (
                Matrix.Translation(c)
                @ Matrix.Rotation(math.radians(0.75), 4, "X")
                @ Matrix.Translation(-c)
                @ o.matrix_world
            )
    for i, (dx, dz, an) in enumerate(((-0.05, 0.02, 0.3), (-0.21, -0.05, 1.1), (-0.02, 0.04, -0.5))):
        ob = [
            o
            for o in bpy.data.objects
            if o.name.split(".")[0] in tuple(f"stool_{k}{i}" for k in ("leg", "pad", "ring", "seat"))
        ]
        seat = [o for o in ob if "seat" in o.name][0]
        c = sum((seat.matrix_world @ Vector(q) for q in seat.bound_box), Vector()) / 8
        for o in ob:
            o.matrix_world = (
                Matrix.Translation(P(dx, 0, dz))
                @ Matrix.Translation(c)
                @ Matrix.Rotation(an, 4, "Z")
                @ Matrix.Translation(-c)
                @ o.matrix_world
            )


def litter(name, pts, seed, s0=0.018, s1=0.045, col="olive"):
    """Dry fallen leaves: small curled blades, each its own size, curl, heading and colour."""
    g = np.random.default_rng(seed)
    V = []
    F_ = []
    C = []
    for x, y, z in pts:
        L_ = g.uniform(s0, s1)
        w = L_ * g.uniform(0.12, 0.21)
        a = g.uniform(0, 6.28)
        cu = g.uniform(-0.5, 0.9) * L_
        tw = g.uniform(-0.6, 0.6)
        d = np.array([math.cos(a), math.sin(a)])
        e = np.array([-d[1], d[0]])
        k = len(V)
        c = np.array(
            [(0.50, 0.40, 0.26), (0.36, 0.27, 0.17), (0.62, 0.58, 0.44), (0.34, 0.38, 0.22)][g.integers(4)]
        ) * g.uniform(0.28, 0.80)
        for i in range(6):
            t = i / 5
            h = w * math.sin(math.pi * min(1, t * 0.94 + 0.04)) ** 0.8
            y0 = y + 0.0012 + abs(cu) * (4 * (t - 0.5) ** 2 if cu > 0 else 1 - 4 * (t - 0.5) ** 2) * 0.35
            for sg in (-1, 1):
                p = d * (t - 0.5) * L_ + e * h * sg
                V.append(tuple(P(x + p[0], y0 + max(0, sg * tw * h) + 0.0004, z + p[1])))
                C.append((*c * (1.1 if sg > 0 else 0.92), 1))
        F_ += [(k + 2 * i, k + 2 * i + 1, k + 2 * i + 3, k + 2 * i + 2) for i in range(5)]
    me = bpy.data.meshes.new(name)
    me.from_pydata(V, [], F_)
    q = me.color_attributes.new("tint", "FLOAT_COLOR", "POINT")
    q.data.foreach_set("color", np.array(C, np.float32).ravel())
    me.materials.append(bpy.data.materials["twig_dry"])
    bpy.data.collections["exterior"].objects.link(bpy.data.objects.new(name, me))


def garden():
    """An ordinary lawn a week after mowing: drier and greener areas, a worn line to the tree, a ragged fringe, weeds, litter."""
    from garden import lawnH, bedf

    g = np.random.default_rng(12)
    nt = bpy.data.materials["grass"].node_tree
    N = nt.nodes
    L = nt.links
    mix = next(x for x in N if x.type == "MIX")
    f = mix.inputs[7].links[0].from_socket
    geo = N.new("ShaderNodeNewGeometry")
    for sc, lo, hi, c, de in (
        (0.55, 0.45, 0.72, (1.75, 1.28, 1.15, 1), 3),
        (2.6, 0.52, 0.75, (1.45, 1.12, 1.05, 1), 4),
        (1.1, 0.55, 0.8, (0.62, 0.74, 0.72, 1), 2),
    ):
        t = N.new("ShaderNodeTexNoise")
        t.inputs["Scale"].default_value = sc
        t.inputs["Detail"].default_value = de
        L.new(geo.outputs["Position"], t.inputs["Vector"])
        r = N.new("ShaderNodeMapRange")
        r.inputs[1].default_value = lo
        r.inputs[2].default_value = hi
        L.new(t.outputs[0], r.inputs[0])
        m = N.new("ShaderNodeMix")
        m.data_type = "RGBA"
        m.blend_type = "MULTIPLY"
        m.inputs[7].default_value = c
        L.new(r.outputs[0], m.inputs[0])
        L.new(f, m.inputs[6])
        f = m.outputs[2]
    fa = bpy.data.objects.get("fallen")
    if fa:
        fa.data.materials[0] = bpy.data.materials["twig_dry"]
    hs = N.new("ShaderNodeHueSaturation")
    hs.inputs["Saturation"].default_value = 0.80
    hs.inputs["Hue"].default_value = 0.492
    L.new(f, hs.inputs["Color"])
    f = hs.outputs[0]
    L.new(f, mix.inputs[7])
    lawn = lambda x, z: z < -3.1 and z > -9.6 and abs(x) < 6.6 and not bedf(x, z)
    pts = [
        (x, lawnH(x, z) + 0.012 + g.uniform(0, 0.012), z)
        for x, z in zip(g.normal(-3.3, 1.35, 300), g.normal(-5.4, 1.15, 300))
        if lawn(x, z)
    ]
    pts += [
        (x, lawnH(x, z) + 0.014, z)
        for x, z in zip(g.uniform(-6.6, 6.6, 150), g.uniform(-9.6, -3.1, 150))
        if lawn(x, z)
    ]
    pts += [
        (x, -0.0175, z) for x, z in zip(g.normal(-2.2, 1.6, 60), -g.uniform(0.4, 2.95, 60)) if abs(x) < 6.4
    ] + [(x, -0.0175, -2.97 + abs(g.normal(0, 0.05))) for x in g.uniform(-6, 6, 90)]
    litter("lv_litter", pts, 5)
    litter(
        "lv_indoor",
        [(x, 0.0005, z) for x, z in ((-2.35, 0.36), (-2.1, 0.62), (-1.72, 0.31), (-2.62, 0.9), (0.9, 0.27))],
        6,
    )
    tu = (
        [o for o in bpy.data.collections["turf_inst"].objects][:4]
        if "turf_inst" in bpy.data.collections
        else []
    )
    me = [o.data for o in bpy.data.objects if o.type == "MESH" and o.data.name.startswith("turf")]
    me = list({m.name: m for m in me}.values())[:4]
    print("turf", [m.name for m in me], flush=True)
    col_ = bpy.data.collections["exterior"]

    def tuft(x, z, h, w):
        o = bpy.data.objects.new("lv_tuft", me[int(g.integers(len(me)))])
        o.matrix_world = (
            Matrix.Translation(P(x, lawnH(x, z) - 0.004, z))
            @ Matrix.Rotation(g.uniform(0, 6.28), 4, "Z")
            @ Matrix.Diagonal((w, w, h, 1))
        )
        col_.objects.link(o)

    if me:
        for x in np.arange(-5.6, 5.4, 0.17):
            tuft(
                x + g.normal(0, 0.05),
                -3.10 - g.uniform(0, 0.05),
                g.uniform(0.75, 1.25),
                g.uniform(0.22, 0.40),
            )
        for x in np.arange(-5.8, 5.5, 0.09):
            if g.random() < 0.75 + 0.25 * math.sin(x * 2.3):
                tuft(
                    x + g.normal(0, 0.04),
                    -3.06 + abs(g.normal(0, 0.035)),
                    g.uniform(0.7, 1.5),
                    g.uniform(0.14, 0.30),
                )
        for i in range(330):
            x, z = g.uniform(-6.4, 6.3), g.uniform(-9.7, -3.2)
            if lawn(x, z) and any(bedf(x + a, z + b) for a, b in ((0.22, 0), (-0.22, 0), (0, -0.22))):
                tuft(x, z, g.uniform(0.9, 1.6), g.uniform(0.3, 0.55))
    from house import append

    for k, only, n in (
        ("dandelion_01", "dandelion_01_c_LOD0", 9),
        ("dandelion_01", "dandelion_01_e_LOD0", 10),
        ("weed_plant_02", "weed_plant_02_b_LOD0", 12),
    ):
        o = (
            append(k, (0, 0, 0), 0, 1.0, only=only, name="lv_weed", group="exterior")
            or bpy.data.objects["lv_weed"]
        )
        o = [q for q in bpy.data.objects if q.name.startswith("lv_weed")][-1]
        m = o.data
        bpy.data.objects.remove(o)
        for i in range(n):
            for _ in range(30):
                x, z = g.uniform(-5.4, 5.0), g.uniform(-8.6, -3.2)
                if lawn(x, z):
                    break
            q = bpy.data.objects.new("lv_weed", m)
            q.matrix_world = (
                Matrix.Translation(P(x, lawnH(x, z) + 0.004, z))
                @ Matrix.Rotation(g.uniform(0, 6.28), 4, "Z")
                @ Matrix.Scale(g.uniform(0.7, 1.3), 4)
            )
            col_.objects.link(q)


def dooropen(s=2.45):
    """The sliding panel pushed back over the fixed one, as it stands on a warm afternoon."""
    for n in ("glass_door", "door"):
        for o in bpy.data.collections[n].objects:
            o.matrix_world = Matrix.Translation((s, 0, 0)) @ o.matrix_world


def val(nt, op, a, b=0.0, c=0.0):
    m = nt.nodes.new("ShaderNodeMath")
    m.operation = op
    for i, v in ((0, a), (1, b), (2, c)):
        if isinstance(v, (int, float)):
            m.inputs[i].default_value = v
        else:
            nt.links.new(v, m.inputs[i])
    return m.outputs[0]


def speck(nt, scale, detail=2.0, vec=None):
    t = nt.nodes.new("ShaderNodeTexNoise")
    t.inputs["Scale"].default_value = scale
    t.inputs["Detail"].default_value = detail
    t.normalize = True
    if vec is None:
        vec = nt.nodes.new("ShaderNodeNewGeometry").outputs["Position"]
    nt.links.new(vec, t.inputs["Vector"])
    return t.outputs[0]


def floor():
    """Boards as laid: each slightly crowned and leaning, joints that hold dirt instead of catching the sky, a finish worn unevenly along the walked line."""
    nt, N, L, b, mix = nodes("oak_floor")
    g = N.new("ShaderNodeNewGeometry")
    sx = N.new("ShaderNodeSeparateXYZ")
    L.new(g.outputs["Position"], sx.inputs[0])
    q = val(nt, "DIVIDE", val(nt, "ADD", sx.outputs[0], 5.5), 0.19)
    f = val(nt, "SUBTRACT", val(nt, "MULTIPLY", val(nt, "FRACT", q), 2.0), 1.0)
    w = N.new("ShaderNodeTexWhiteNoise")
    w.noise_dimensions = "1D"
    L.new(val(nt, "FLOOR", q), w.inputs["W"])
    lean = val(nt, "SUBTRACT", w.outputs["Value"], 0.5)
    edge = val(nt, "POWER", val(nt, "ABSOLUTE", f), 2.0)
    h = val(
        nt,
        "ADD",
        val(nt, "MULTIPLY", edge, -0.00042),
        val(nt, "MULTIPLY", val(nt, "MULTIPLY", f, lean), 0.00055),
    )
    h = val(nt, "ADD", h, val(nt, "MULTIPLY", speck(nt, 2.6, 1.0), 0.0011))
    u = N.new("ShaderNodeBump")
    u.inputs["Distance"].default_value = 1.0
    u.inputs["Strength"].default_value = 1.0
    L.new(h, u.inputs["Height"])
    L.new(b.inputs["Normal"].links[0].from_socket, u.inputs["Normal"])
    L.new(u.outputs[0], b.inputs["Normal"])
    r = b.inputs["Roughness"].links[0].from_socket
    a = val(nt, "ADD", 0.80, val(nt, "MULTIPLY", speck(nt, 1.7, 4.0), 0.42))
    dust = val(nt, "MULTIPLY", val(nt, "MAXIMUM", val(nt, "SUBTRACT", speck(nt, 240.0, 1.0), 0.63), 0.0), 1.1)
    L.new(val(nt, "ADD", val(nt, "MULTIPLY", r, a), dust), b.inputs["Roughness"])
    m = bpy.data.materials.new("oak_joint")
    m.use_nodes = True
    k = m.node_tree.nodes["Principled BSDF"]
    k.inputs["Base Color"].default_value = (0.045, 0.026, 0.014, 1)
    k.inputs["Roughness"].default_value = 0.95
    k.inputs["Specular IOR Level"].default_value = 0.08
    for o in bpy.data.objects:
        if o.name.startswith("board") and o.type == "MESH":
            me = o.data
            me.materials.append(m)
            for p_ in me.polygons:
                if p_.normal[2] < 0.95:
                    p_.material_index = len(me.materials) - 1


def paving():
    """Limestone that has been outdoors for years: slabs of different tone, tide marks, tannin spots under the tree, joints full of soil."""
    m = bpy.data.materials["limestone"].copy()
    m.name = "paving"
    nt = m.node_tree
    b = next(x for x in nt.nodes if x.type == "BSDF_PRINCIPLED")
    f = b.inputs["Base Color"].links[0].from_socket
    L = nt.links
    tn = next(x for x in nt.nodes if x.type == "VERTEX_COLOR").outputs[0]
    f = math_(
        nt, "MULTIPLY", f, math_(nt, "MULTIPLY", math_(nt, "POWER", tn, (1.6,) * 3), (0.80, 0.785, 0.75))
    )
    for sc, de, lo, hi, c in (
        (0.9, 5, 0.44, 0.72, (0.70, 0.675, 0.62, 1)),
        (7.0, 3, 0.54, 0.70, (0.80, 0.775, 0.72, 1)),
        (34.0, 2, 0.66, 0.74, (0.50, 0.44, 0.35, 1)),
    ):
        r = nt.nodes.new("ShaderNodeMapRange")
        r.interpolation_type = "SMOOTHSTEP"
        r.inputs[1].default_value = lo
        r.inputs[2].default_value = hi
        L.new(speck(nt, sc, de), r.inputs[0])
        x = nt.nodes.new("ShaderNodeMix")
        x.data_type = "RGBA"
        x.blend_type = "MULTIPLY"
        x.inputs[7].default_value = c
        L.new(r.outputs[0], x.inputs[0])
        L.new(f, x.inputs[6])
        f = x.outputs[2]
    L.new(f, b.inputs["Base Color"])
    j = bpy.data.materials.new("pave_joint")
    j.use_nodes = True
    k = j.node_tree.nodes["Principled BSDF"]
    k.inputs["Base Color"].default_value = (0.15, 0.125, 0.09, 1)
    k.inputs["Roughness"].default_value = 1
    k.inputs["Specular IOR Level"].default_value = 0.05
    for o in bpy.data.objects:
        if o.name.split(".")[0] == "paver":
            me = o.data
            me.materials.clear()
            me.materials.append(m)
            me.materials.append(j)
            for q in me.polygons:
                q.material_index = int(q.normal[2] < 0.95)


def own(names, base, fn):
    """A private copy of a shared material for a few objects, so one object can be worn without touching the rest."""
    m = bpy.data.materials[base].copy()
    m.name = base + "_" + names[0]
    fn(m.node_tree, next(x for x in m.node_tree.nodes if x.type == "BSDF_PRINCIPLED"))
    for o in bpy.data.objects:
        if o.name.split(".")[0] in names and o.type == "MESH":
            for i, k in enumerate(o.data.materials):
                if k and k.name == base:
                    o.data.materials[i] = m


def rough_cast(scale, depth, r0, r1):
    def f(nt, b):
        u = nt.nodes.new("ShaderNodeBump")
        u.inputs["Distance"].default_value = depth
        nt.links.new(speck(nt, scale, 3.0), u.inputs["Height"])
        nt.links.new(u.outputs[0], b.inputs["Normal"])
        L = nt.links
        L.new(val(nt, "ADD", r0, val(nt, "MULTIPLY", speck(nt, 38.0, 4.0), r1 - r0)), b.inputs["Roughness"])

    return f


def props():
    """Everyday objects at arm's length: cast iron that looks cast, thrown pottery, printed labels, a phone with a camera."""
    own(["dr_kettle"], "steel_black", rough_cast(330.0, 0.0009, 0.42, 0.80))
    own(["dr_jar"], "ceramic", rough_cast(46.0, 0.0011, 0.10, 0.42))
    own(["pend", "canopy"], "ceramic_dark", rough_cast(900.0, 0.00012, 0.38, 0.62))
    own(["dr_oil"], "black_glass", rough_cast(20.0, 0.0002, 0.05, 0.32))
    own(["lv_phone"], "black_glass", rough_cast(500.0, 0.00004, 0.30, 0.62))

    def label(at, r, y0, y1, a0, a1, mat="paper"):
        grid(
            "lv_label",
            40,
            8,
            lambda u, v: (
                at[0] + (r + 0.0004) * math.cos(a0 + (a1 - a0) * u),
                y0 + (y1 - y0) * v,
                at[1] + (r + 0.0004) * math.sin(a0 + (a1 - a0) * u),
            ),
            lambda u, v: (u, v),
            mat,
            "interior",
        )

    label((3.80, 4.94), 0.033, 0.945, 1.010, 2.2, 4.9)
    label((2.98, 6.82), 0.034, 0.945, 1.025, -3.0, -0.9)
    for at, r, y, n, a0 in (((3.80, 4.94), 0.033, 0.988, 3, 3.1), ((2.98, 6.82), 0.034, 0.995, 4, -2.4)):
        for i in range(n):
            label(
                at,
                r + 0.0003,
                y - 0.011 * i - (0.004 if i == 0 else 0.0016),
                y - 0.011 * i,
                a0,
                a0 + (0.95 if i == 0 else 0.75 - 0.12 * i),
                "rubber",
            )
    c, s = math.cos(-0.35), math.sin(-0.35)
    w = lambda a, b: (-1.019 + a * c + b * s, 3.244 - a * s + b * c)
    T0 = 0.3602 + 0.0082
    for a, b in ((-0.020, -0.056), (-0.020, -0.036), (-0.003, -0.046)):
        x, z = w(a, b)
        lathe(
            "lv_lens",
            [(0, 0.0010), (0.0058, 0.0010), (0.0066, 0.0018), (0.0072, 0.0018), (0.0074, 0)],
            (x, T0, z),
            "black_glass",
            n=32,
        )


def scanfloor():
    """The boards' look comes from a scan of a real worn floor (Poly Haven wood_floor_worn, CC0): 13 boards to 2 m. Every board is slid along
    its length by whole nail spacings, picked at random, so the knots and stains never line up into a repeat.
    """
    for o in bpy.data.objects:
        if o.name.startswith("board") and o.type == "MESH":
            o.hide_render = True
            o.hide_viewport = True
    me = bpy.data.meshes.new("scanfloor")
    me.from_pydata(
        [tuple(P(*q)) for q in ((-5.5, 0, 0), (5.5, 0, 0), (5.5, 0, 7), (-5.5, 0, 7))], [], [(0, 3, 2, 1)]
    )
    u = me.uv_layers.new(name="UVMap")
    for l in me.loops:
        x, y, z = me.vertices[l.vertex_index].co
        u.data[l.index].uv = (-y / 2, (x + 5.5) / 2)
    if me.polygons[0].normal[2] < 0:
        me.flip_normals()
    m = bpy.data.materials.new("scanfloor")
    m.use_nodes = True
    nt = m.node_tree
    N = nt.nodes
    L = nt.links
    b = N["Principled BSDF"]
    g = N.new("ShaderNodeUVMap")
    g.uv_map = "UVMap"
    sx = N.new("ShaderNodeSeparateXYZ")
    L.new(g.outputs[0], sx.inputs[0])
    r = val(nt, "MULTIPLY", val(nt, "ADD", sx.outputs[1], (35.6 / 1024) % (1 / 13)), 13.0)
    w = N.new("ShaderNodeTexWhiteNoise")
    w.noise_dimensions = "1D"
    L.new(val(nt, "FLOOR", r), w.inputs["W"])
    sh = val(nt, "MULTIPLY", val(nt, "FLOOR", val(nt, "MULTIPLY", w.outputs["Value"], 8.0)), 0.25)
    c = N.new("ShaderNodeCombineXYZ")
    L.new(val(nt, "ADD", sx.outputs[0], sh), c.inputs[0])
    L.new(sx.outputs[1], c.inputs[1])

    def im(n, srgb):
        t = N.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load((ROOT + "/build/scans/wfw/") + n + ".jpg", check_existing=True)
        t.image.colorspace_settings.name = "sRGB" if srgb else "Non-Color"
        t.interpolation = "Cubic"
        L.new(c.outputs[0], t.inputs[0])
        return t.outputs[0]

    h = N.new("ShaderNodeHueSaturation")
    h.inputs["Hue"].default_value = 0.524
    h.inputs["Saturation"].default_value = 0.70
    h.inputs["Value"].default_value = 1.16
    L.new(im("Diffuse", True), h.inputs["Color"])
    tone = val(nt, "ADD", 0.90, val(nt, "MULTIPLY", w.outputs["Value"], 0.18))
    q = N.new("ShaderNodeCombineColor")
    [L.new(tone, q.inputs[i]) for i in range(3)]
    L.new(math_(nt, "MULTIPLY", h.outputs[0], q.outputs[0]), b.inputs["Base Color"])
    n = N.new("ShaderNodeNormalMap")
    n.uv_map = "UVMap"
    n.inputs["Strength"].default_value = 1.0
    L.new(im("nor_gl", False), n.inputs["Color"])
    f = val(nt, "SUBTRACT", val(nt, "MULTIPLY", val(nt, "FRACT", r), 2.0), 1.0)
    lean = val(nt, "SUBTRACT", w.outputs["Value"], 0.5)
    k = val(
        nt,
        "ADD",
        val(nt, "MULTIPLY", val(nt, "MULTIPLY", f, f), -0.0005),
        val(nt, "MULTIPLY", val(nt, "MULTIPLY", f, lean), 0.0007),
    )
    k = val(nt, "ADD", k, val(nt, "MULTIPLY", speck(nt, 2.2, 1.0), 0.0012))
    bu = N.new("ShaderNodeBump")
    bu.inputs["Distance"].default_value = 1.0
    bu.inputs["Strength"].default_value = 1.0
    L.new(k, bu.inputs["Height"])
    L.new(n.outputs[0], bu.inputs["Normal"])
    L.new(bu.outputs[0], b.inputs["Normal"])
    a = val(
        nt,
        "ADD",
        0.22,
        val(
            nt,
            "ADD",
            val(nt, "MULTIPLY", w.outputs["Value"], 0.12),
            val(nt, "MULTIPLY", speck(nt, 1.6, 4.0), 0.42),
        ),
    )
    L.new(
        val(
            nt,
            "ADD",
            val(nt, "MULTIPLY", im("Rough", False), a),
            val(
                nt, "MULTIPLY", val(nt, "MAXIMUM", val(nt, "SUBTRACT", speck(nt, 240.0, 1.0), 0.64), 0.0), 0.9
            ),
        ),
        b.inputs["Roughness"],
    )
    b.inputs["Specular IOR Level"].default_value = 0.42
    me.materials.append(m)
    bpy.data.collections["interior"].objects.link(bpy.data.objects.new("scanfloor", me))


def turn(name, rot, at):
    """Tip an object about its own middle (degrees about x, y, z in Blender axes), then set its lowest point on height at[1] and its middle at at[0], at[2]."""
    o = next(q for q in bpy.data.objects if q.name.split(".")[0] == name)
    v = np.empty(len(o.data.vertices) * 3, np.float32)
    o.data.vertices.foreach_get("co", v)
    v = v.reshape(-1, 3)
    from mathutils import Euler

    R = np.array(Euler([math.radians(a) for a in rot]).to_matrix())
    c = (v.max(0) + v.min(0)) / 2
    v = (v - c) @ R.T
    e = (v.max(0) + v.min(0)) / 2
    v -= np.array([e[0], e[1], v[:, 2].min()])
    v += np.array(P(*at))
    o.data.vertices.foreach_set("co", v.astype(np.float32).ravel())
    o.data.update()
    o.matrix_world = Matrix()
    return o


def used():
    """The middle of an ordinary week: things put down where they were last used, touching and overlapping."""
    from house import append

    A = lambda k, at, yaw, s, n, only=None, **w: append(k, at, yaw, s, name="us_" + n, only=only, **w)
    # corner by the door: opened parcel, football, ukulele against the wall, books that ran out of shelf
    A("cardboard_box_01", (5.13, 0, 2.50), 0.12, 0.92, "box")
    A("football", (4.90, 0, 2.19), 1.0, 1.0, "ball", "football_inflated")
    A("Ukulele_01", (5.3, 0, 3.25), 0, 1.0, "uke")
    turn("us_uke", (-13, 16, -74), (5.30, 0.0, 2.80))
    turn("lv_boot", (4, 83, 35), (4.30, 0, 0.62))
    # shelves
    A("Camera_01", (5.37, 1.16, 1.72), -1.2, 1.0, "cam", "Camera_01")
    A("binoculars", (5.37, 1.56, 2.30), 0.9, 1.0, "bino")
    A("lambis_shell", (5.36, 1.16, 3.40), 0.6, 1.1, "shell")
    # kitchen worktop
    A("bananas", (2.80, 0.90, 6.74), 0.4, 1.0, "ban", "bananas_bunch")
    A("modified_thermos", (3.70, 0.90, 6.84), 2.0, 0.9, "flask")
    A("yellow_onion", (2.62, 0.90, 6.80), 0, 1.0, "onion")
    A("wooden_spoon", (3.02, 0.90, 6.55), 1.9, 1.0, "spoon")
    # island: post and lists, a bottle from last night
    A("office_notepads", (3.10, 0.92, 4.36), 0.3, 1.0, "a4", "office_notepads_a4_b")
    A("office_notepads", (3.02, 0.9206, 4.31), 0.75, 1.0, "a4b", "office_notepads_a4_c")
    A("office_notepads", (2.70, 0.92, 4.74), 1.1, 1.0, "pad", "office_notepads_note_stack")
    A("stationery_supplies", (2.67, 0.931, 4.73), 0.5, 1.0, "pen", "stationery_supplies_pen_blue")
    A("stationery_supplies", (3.06, 0.9215, 4.27), 2.2, 1.0, "pencil", "stationery_supplies_pencil_used")
    A("wine_bottles_01", (4.24, 0.92, 4.36), 1.0, 1.0, "wine", "wine_bottles_01_burgundy")
    for i, (k, x, z, a) in enumerate((("postcard_12", -1.20, 2.80, 0.5), ("postcard_14", -1.26, 2.70, 1.3))):
        A("postcard_set_01", (x, 0.3602 + 0.0004 * i, z), a, 1.0, f"card{i}", k)


def marks():
    """Shoes and vacuum cleaners along the skirting, hands round the switch, a faint tide of dust up the walls."""
    nt, N, L, b, mix = nodes("plaster")
    f = b.inputs["Base Color"].links[0].from_socket
    g = N.new("ShaderNodeNewGeometry")
    s = N.new("ShaderNodeSeparateXYZ")
    L.new(g.outputs["Position"], s.inputs[0])
    z = s.outputs[2]
    low = val(nt, "MAXIMUM", val(nt, "SUBTRACT", 1.0, val(nt, "MULTIPLY", z, 1.9)), 0.0)
    st = math_(nt, "MULTIPLY", g.outputs["Position"], (1.0, 1.0, 3.2))
    sc = val(nt, "MAXIMUM", val(nt, "SUBTRACT", speck(nt, 11.0, 6.0, st), 0.565), 0.0)
    fine = val(nt, "MAXIMUM", val(nt, "SUBTRACT", speck(nt, 3.1, 5.0), 0.52), 0.0)
    d = val(
        nt,
        "ADD",
        val(nt, "MULTIPLY", val(nt, "MULTIPLY", low, low), val(nt, "MULTIPLY", sc, 2.4)),
        val(nt, "ADD", val(nt, "MULTIPLY", low, 0.035), val(nt, "MULTIPLY", fine, 0.22)),
    )
    p = N.new("ShaderNodeVectorMath")
    p.operation = "DISTANCE"
    L.new(g.outputs["Position"], p.inputs[0])
    p.inputs[1].default_value = tuple(P(5.5, 1.08, 6.055))
    hd = val(
        nt,
        "MULTIPLY",
        val(nt, "MAXIMUM", val(nt, "SUBTRACT", 1.0, val(nt, "MULTIPLY", p.outputs["Value"], 6.0)), 0.0),
        0.16,
    )
    d = val(nt, "MINIMUM", val(nt, "ADD", d, hd), 0.5)
    x = N.new("ShaderNodeMix")
    x.data_type = "RGBA"
    x.blend_type = "MULTIPLY"
    x.inputs[7].default_value = (0.42, 0.38, 0.33, 1)
    L.new(d, x.inputs[0])
    L.new(f, x.inputs[6])
    L.new(x.outputs[2], b.inputs["Base Color"])


def sink():
    """The island top and its carcass are cut open over the basin, which sits under the stone with a drain in its floor."""
    cut = {}
    for n, e in (("isl_top", 0.004), ("isl_core", -0.012)):
        cut[n] = (
            box("cut_" + n, (3.0 + e, 0.70, 4.5 + e), (3.72 - e, 1.0, 4.92 - e), "brushed", bev=0)
            or bpy.data.objects["cut_" + n]
        )
        cut[n].hide_render = True
    for o in bpy.data.objects:
        n = o.name.split(".")[0]
        if n in ("isl_top", "isl_core"):
            m = o.modifiers.new("sink", "BOOLEAN")
            m.operation = "DIFFERENCE"
            m.object = cut[n]
            m.solver = "EXACT"
            print("SINK cut", o.name, flush=True)
        elif n == "sink":
            for v in o.data.vertices:
                w = o.matrix_world @ v.co
                if w.z > 0.88:
                    w.z = 0.8795
                    v.co = o.matrix_world.inverted() @ w
    lathe(
        "drain",
        [(0, 0.7262), (0.018, 0.7262), (0.021, 0.7290), (0.041, 0.7290), (0.044, 0.7255)],
        (3.36, 0, 4.71),
        "brushed",
        n=40,
    )
    lathe("drain_in", [(0, 0.7295), (0.019, 0.7295)], (3.36, 0, 4.71), "dark_gap", n=30)


def towel():
    """A used cotton cloth over the oven bar: the resting shape of a simulated sheet (towel.py), thickened, with a stitched hem."""
    o = bpy.data.objects.get("dr_towel")
    if not o:
        return
    d = np.load(os.path.join(os.path.dirname(os.path.abspath(__file__)), "towel.npz"))
    I = o.matrix_world.inverted()
    me = bpy.data.meshes.new("towel")
    me.from_pydata(
        [tuple(I @ Vector([float(k) for k in q])) for q in d["co"]],
        [],
        [tuple(int(k) for k in f) for f in d["faces"]],
    )
    for m in o.data.materials:
        me.materials.append(m)
    l = me.uv_layers.new(name="UVMap")
    for q in me.loops:
        l.data[q.index].uv = d["uv"][q.vertex_index]
    for q in me.polygons:
        q.use_smooth = True
    for k in o.data.color_attributes:  # the weave's tint lives in the vertex colours
        c = me.color_attributes.new(k.name, k.data_type, k.domain)
        v = tuple(k.data[0].color)
        ix = [l.vertex_index for l in me.loops] if k.domain == "CORNER" else range(len(me.vertices))
        for q, i in zip(c.data, ix):
            t = 0.72 - d["uv"][i][1] / d["uv"][:, 1].max() * 0.72
            f = (0.34, 0.42, 0.55) if 0.060 < t < 0.082 or 0.094 < t < 0.101 else (1, 1, 1)
            q.color = (v[0] * f[0], v[1] * f[1], v[2] * f[2], v[3])  # two woven stripes above the front hem
    U = d["uv"] / d["uv"].max(0)
    g = o.vertex_groups
    o.modifiers.clear()
    o.data = me
    g.clear()
    h = g.new(name="hem")
    for i, (a, b) in enumerate(U):
        h.add([i], 1.0 if min(a, 1 - a) * 0.50 < 0.009 or min(b, 1 - b) * 0.72 < 0.013 else 0.42, "REPLACE")
    q = o.modifiers.new("soft", "SUBSURF")
    q.levels = q.render_levels = 1
    q = o.modifiers.new("thick", "SOLIDIFY")
    q.thickness = 0.0034
    q.offset = 0
    q.vertex_group = "hem"


def table():
    for q in nodes("oak_cab")[1]:
        if q.type == "MAPPING":
            q.inputs["Scale"].default_value = [v * 1.55 for v in q.inputs["Scale"].default_value]
    nt, N, L, b, mix = nodes("walnut")
    for q in N:
        if q.type == "MAPPING":
            q.inputs["Scale"].default_value = [v * 1.9 for v in q.inputs["Scale"].default_value]
        if q.type == "NORMAL_MAP":
            q.inputs["Strength"].default_value = 0.28


def leaves():
    """Every olive leaf gets its own cupping, curl and width, and a coordinate of its own for midrib, veins, dry tips and spots."""
    g = np.random.default_rng(8)
    objs = [o for o in bpy.data.objects if o.name.split(".")[0] in ("olive_leaves", "olive_leaves2")]
    for o in objs:
        me = o.data
        n = len(me.vertices)
        co = np.empty(n * 3, np.float32)
        me.vertices.foreach_get("co", co)
        co = co.reshape(-1, 3)
        nl = len(me.loops)
        lv = np.empty(nl, np.int32)
        me.loops.foreach_get("vertex_index", lv)
        st = np.empty(len(me.polygons), np.int32)
        me.polygons.foreach_get("loop_start", st)
        tot = np.empty(len(st), np.int32)
        me.polygons.foreach_get("loop_total", tot)
        a = lv[st]
        q = np.nonzero(
            (tot[:-5] == 4)
            & (tot[3:-2] == 4)
            & (tot[4:-1] == 3)
            & (tot[5:] == 3)
            & (a[1:-4] == a[:-5] + 1)
            & (a[2:-3] == a[:-5] + 3)
            & (a[4:-1] == a[:-5] + 6)
            & (lv[np.minimum(st[4:-1] + 2, nl - 1)] == a[:-5] + 9)
        )[0]
        b = a[q]
        k = len(b)
        I = b[:, None] + np.arange(10)
        V = co[I]
        ax = V[:, 9] - V[:, 1]
        L = np.linalg.norm(ax, axis=1, keepdims=True) + 1e-9
        ax = ax / L
        w = V[:, 5] - V[:, 3]
        wd = np.linalg.norm(w, axis=1, keepdims=True) + 1e-9
        nr = np.cross(ax, w / wd)
        nr /= np.linalg.norm(nr, axis=1, keepdims=True) + 1e-9
        curl = g.normal(-0.17, 0.20, (k, 1)) * L
        twist = g.normal(0, 0.55, (k, 1))
        cup = g.uniform(0.05, 0.20, (k, 1)) * wd
        ws = g.uniform(0.72, 1.22, (k, 1))
        side = g.normal(0, 0.07, (k, 1)) * L
        sd = w / wd
        for r, t in ((0, 0.0), (1, 0.33), (2, 0.68)):
            m = V[:, r * 3 + 1].copy()
            for c in (0, 2):
                V[:, r * 3 + c] = m + (V[:, r * 3 + c] - m) * ws * (
                    g.uniform(0.86, 1.1, (k, 1)) if r else 1.0
                )
            if r:
                V[:, r * 3 + 1] -= nr * cup * (1.0 if r == 1 else 0.7)
            V[:, r * 3] += nr * twist * t * wd * 0.5
            V[:, r * 3 + 2] -= nr * twist * t * wd * 0.5
            V[:, r * 3 : r * 3 + 3] += (nr * curl * t * t + sd * side * t * t)[:, None]
        V[:, 9] += nr * curl + sd * side
        co[I] = V
        me.vertices.foreach_set("co", co.ravel())
        d = np.zeros((n, 4), np.float32)
        d[:, 0] = 0.5
        d[:, 1] = 0.5
        d[:, 2] = 0.5
        d[I, 0] = np.array([0, 0.5, 1, 0, 0.5, 1, 0, 0.5, 1, 0.5])
        d[I, 1] = np.array([0, 0, 0, 0.33, 0.33, 0.33, 0.68, 0.68, 0.68, 1.0])
        d[I, 2] = g.random((k, 1))
        d[:, 3] = 1
        c = me.attributes.new("lf", "FLOAT_COLOR", "POINT")
        c.data.foreach_set("color", d.ravel())
        me.update()
        print("LEAVES", o.name, k, n, flush=True)
    m = objs[0].data.materials[0].copy()
    m.name = "leaf_near"
    for o in objs:
        o.data.materials[0] = m
    eye = np.array(P(-1.95, 1.7, -4.4))
    new = []
    for o in objs:  # leaves within reach of the eye are rounded off; the other hundred thousand stay simple
        from scipy.sparse import coo_matrix
        from scipy.sparse.csgraph import connected_components

        me = o.data
        n = len(me.vertices)
        co = np.empty(n * 3, np.float32)
        me.vertices.foreach_get("co", co)
        e_ = np.empty(len(me.edges) * 2, np.int32)
        me.edges.foreach_get("vertices", e_)
        e_ = e_.reshape(-1, 2)
        _, lab = connected_components(
            coo_matrix((np.ones(len(e_), np.int8), (e_[:, 0], e_[:, 1])), (n, n)), directed=False
        )
        near = np.zeros(lab.max() + 1, bool)
        near[lab[np.linalg.norm(co.reshape(-1, 3) - eye, axis=1) < 1.05]] = True
        near = near[lab]
        d = o.copy()
        d.data = o.data.copy()
        d.name = "olive_leaves_close"
        bpy.data.collections["olive"].objects.link(d)
        for q, close in ((o, False), (d, True)):
            bm = bmesh.new()
            bm.from_mesh(q.data)
            bmesh.ops.delete(bm, geom=[v for v in bm.verts if near[v.index] != close], context="VERTS")
            bm.to_mesh(q.data)
            bm.free()
            q.data.polygons.foreach_set("use_smooth", np.ones(len(q.data.polygons), bool))
            q.data.update()
        print("CLOSE", len(d.data.polygons), flush=True)
        bpy.data.objects.remove(
            d
        )  # a leaf this near the lens is a green smear in a real picture and a cut-out in ours
    nt = m.node_tree
    N = nt.nodes
    L = nt.links
    b = next(x for x in N if x.type == "BSDF_PRINCIPLED")
    mul = b.inputs["Base Color"].links[0].from_node
    t = N.new("ShaderNodeAttribute")
    t.attribute_name = "lf"
    e = N.new("ShaderNodeSeparateColor")
    L.new(t.outputs["Color"], e.inputs[0])
    x = val(nt, "ABSOLUTE", val(nt, "SUBTRACT", val(nt, "MULTIPLY", e.outputs[0], 2.0), 1.0))
    y = e.outputs[1]
    r = e.outputs[2]
    pick = val(nt, "FRACT", val(nt, "MULTIPLY", r, 7.31))
    pick = val(nt, "FLOOR", val(nt, "MULTIPLY", pick, 4.03))
    at = N.new("ShaderNodeCombineXYZ")
    L.new(
        val(
            nt,
            "DIVIDE",
            val(nt, "ADD", pick, val(nt, "ADD", 0.02, val(nt, "MULTIPLY", e.outputs[0], 0.96))),
            5.0,
        ),
        at.inputs[0],
    )
    L.new(val(nt, "ADD", 0.01, val(nt, "MULTIPLY", y, 0.98)), at.inputs[1])
    ph = N.new("ShaderNodeTexImage")
    ph.image = bpy.data.images.load(T + "leaf_photo.png", check_existing=True)
    ph.interpolation = "Cubic"
    ph.extension = "EXTEND"
    L.new(at.outputs[0], ph.inputs[0])
    lum = val(nt, "ADD", 0.62, val(nt, "MULTIPLY", r, 0.66))
    q = N.new("ShaderNodeCombineColor")
    [L.new(lum, q.inputs[i]) for i in range(3)]
    back = N.new("ShaderNodeNewGeometry").outputs["Backfacing"]
    f = math_(nt, "MULTIPLY", math_(nt, "MULTIPLY", ph.outputs[0], (2.38, 2.38, 2.38)), q.outputs[0])
    pale = N.new("ShaderNodeMix")
    pale.data_type = "RGBA"
    pale.blend_type = "MULTIPLY"
    pale.inputs[7].default_value = (1.55, 1.40, 1.75, 1)
    L.new(back, pale.inputs[0])
    L.new(f, pale.inputs[6])
    L.new(pale.outputs[2], mul.inputs[6])
    gr = N.new("ShaderNodeRGBToBW")
    L.new(ph.outputs[0], gr.inputs[0])
    dry = val(
        nt,
        "MINIMUM",
        val(
            nt,
            "MAXIMUM",
            val(
                nt,
                "MULTIPLY",
                val(
                    nt,
                    "SUBTRACT",
                    val(
                        nt,
                        "ADD",
                        val(nt, "MULTIPLY", y, 0.30),
                        val(
                            nt,
                            "ADD",
                            val(nt, "MULTIPLY", speck(nt, 95.0, 3.0), 0.9),
                            val(nt, "ADD", val(nt, "MULTIPLY", r, 0.22), val(nt, "MULTIPLY", x, 0.10)),
                        ),
                    ),
                    1.02,
                ),
                9.0,
            ),
            0.0,
        ),
        1.0,
    )
    z = N.new("ShaderNodeMix")
    z.data_type = "RGBA"
    z.inputs[7].default_value = (0.155, 0.085, 0.032, 1)
    L.new(dry, z.inputs[0])
    L.new(mul.outputs[2], z.inputs[6])
    for l in [l for l in list(mul.outputs[2].links) if l.to_node != z]:
        to = l.to_socket
        L.remove(l)
        L.new(z.outputs[2], to)
    u = N.new("ShaderNodeBump")
    u.inputs["Distance"].default_value = 0.0006
    L.new(gr.outputs[0], u.inputs["Height"])
    L.new(u.outputs[0], b.inputs["Normal"])
    L.new(val(nt, "ADD", 0.42, val(nt, "MULTIPLY", speck(nt, 60.0), 0.3)), b.inputs["Roughness"])
    b.inputs["Specular IOR Level"].default_value = 0.35


def joints(w):
    """Branches are swept tubes, open at both ends: close them, seat each one inside the branch that bears it, and let the tips run out to a point."""
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    from scipy.spatial import cKDTree

    n = len(w.vertices)
    c = np.empty(n * 3, np.float32)
    w.vertices.foreach_get("co", c)
    c = c.reshape(-1, 3)
    no = np.empty(n * 3, np.float32)
    w.vertices.foreach_get("normal", no)
    no = no.reshape(-1, 3)
    e = np.empty(len(w.edges) * 2, np.int32)
    w.edges.foreach_get("vertices", e)
    e = e.reshape(-1, 2)
    lab = connected_components(
        coo_matrix((np.ones(len(e), np.int8), (e[:, 0], e[:, 1])), (n, n)), directed=False
    )[1]
    o = np.argsort(lab, kind="stable")
    cut = np.r_[0, np.nonzero(np.diff(lab[o]))[0] + 1, n]
    pos = np.empty(n, int)
    pos[o] = np.arange(n)
    ea, eb = np.sort(pos[e], 1).T
    far = np.zeros(n, int)
    np.maximum.at(
        far, ea, eb - ea
    )  # the first vertex of a tube is joined to its neighbours and to the ring above: that gives the ring's size
    big = np.bincount(lab)[lab] > 6000
    B = cKDTree(c[big])
    bn = no[big]
    bc = c[big]
    T = []
    for u, v in zip(cut[:-1], cut[1:]):
        i = o[u:v]
        k = int(far[u])
        if len(i) > 6000 or k < 3 or len(i) % k or len(i) < 2 * k:
            continue
        T.append((i.reshape(-1, k), c[i].reshape(-1, k, 3).mean(1)))
    pts = []
    own = []
    rad = []
    for t, (I, cen) in enumerate(T):
        r = np.linalg.norm(c[I] - cen[:, None], axis=2).mean(1)
        for s_ in np.linspace(0, 1, 12, endpoint=False):
            pts.append(cen[:-1] * (1 - s_) + cen[1:] * s_)
            rad.append(r[:-1] * (1 - s_) + r[1:] * s_)
            own.append(np.full(len(cen) - 1, t))
    pts, rad, own = map(np.concatenate, (pts, rad, own))
    K = cKDTree(pts)
    moved = []
    caps = []
    lost = 0
    new = c.copy()
    for t, (I, cen) in enumerate(T):
        R = c[I] - cen[:, None]
        r = np.linalg.norm(R, axis=2).mean(1)
        st = np.r_[0, np.cumsum(np.linalg.norm(np.diff(cen, axis=0), axis=1))]
        cen = cen.copy()
        d, j = K.query(cen[0], k=200)
        m = (own[j] != t) & (rad[np.minimum(j, len(rad) - 1)] > 0.6 * r[0])
        ok = m.any()
        db, jb = B.query(cen[0])
        inside = ((cen[0] - bc[jb]) * bn[jb]).sum() < 0
        if not inside:
            to = None
            gap = d[m][0] - rad[j[m][0]] if ok else 9.0
            if gap > 0 and gap <= db:
                to = pts[j[m][0]] if d[m][0] < 0.12 else None
            elif gap > 0:
                to = bc[jb] - bn[jb] * 0.010 if db < 0.12 else None
            if gap > 0 and to is None:
                lost += 1
            if to is not None:
                D = min(0.25, st[-1])
                f = (1 - np.clip(st / D, 0, 1)) ** 2
                moved.append(float(np.linalg.norm(to - cen[0])))
                cen += (to - cen[0]) * f[:, None]
        s_ = np.ones(len(r))
        s_[0] = 0.5
        if r[0] > 0.010 and B.query(cen[0])[0] < 1.7 * r[0]:
            a_ = cen[0] - cen[1]
            cen[0] += a_ / np.linalg.norm(a_) * 2 * r[0]
            s_[0] = 0.72  # it carries on from a limb's end: sleeve it over that end
        if r[-1] > 0.0016:
            D = min(0.45, 0.6 * st[-1])
            f = np.clip((st[-1] - st) / D, 0, 1) ** 0.7
            s_ *= np.maximum(f, np.minimum(1, 0.0012 / r))
        new[I] = cen[:, None] + R * s_[:, None, None]
        caps += [(I[0][::-1], cen[0]), (I[-1], cen[-1])]
    w.vertices.foreach_set("co", new.ravel())
    bm = bmesh.new()
    bm.from_mesh(w)
    bm.verts.ensure_lookup_table()
    caps = [([bm.verts[int(i)] for i in I], q) for I, q in caps]
    for vs, q in caps:
        v = bm.verts.new(q)
        for x, y in zip(vs, vs[1:] + vs[:1]):
            bm.faces.new((x, y, v)).smooth = True
    bm.to_mesh(w)
    bm.free()
    w.update()
    print(
        "JOINTS",
        len(T),
        "of",
        len(cut) - 1,
        "seated",
        len(moved),
        np.round(np.percentile(moved, [50, 95, 100]), 3) if moved else "",
        "loose",
        lost,
        flush=True,
    )


def relief(depth=0.017, reach=2.7, cuts=2):
    """Real bark relief: the limbs near the eye get a fine mesh that the scanned bark pushes in and out, so outlines are rough and ridges shade each other. The thinner the limb, the shallower its bark.
    Where two limbs meet, the scan's grain breaks off: there the skin is rounded into a collar and covered by the dark, crumpled ridge that real forks grow.
    """
    from mathutils.bvhtree import BVHTree
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    from scipy.spatial import cKDTree

    o = bpy.data.objects["olive_wood"]
    w = o.data
    n = len(w.vertices)
    c = np.empty(n * 3, np.float32)
    w.vertices.foreach_get("co", c)
    c = c.reshape(-1, 3)
    no = np.empty(n * 3, np.float32)
    w.vertices.foreach_get("normal", no)
    no = no.reshape(-1, 3)
    e = np.empty(len(w.edges) * 2, np.int32)
    w.edges.foreach_get("vertices", e)
    e = e.reshape(-1, 2)
    lab = connected_components(
        coo_matrix((np.ones(len(e), np.int8), (e[:, 0], e[:, 1])), (n, n)), directed=False
    )[1]
    big = np.bincount(lab)[lab] > 6000
    eye = np.array(P(-1.95, 1.64, -4.45))
    near = big & (np.linalg.norm(c - eye, axis=1) < reach)
    lv = np.empty(len(w.loops), np.int32)
    w.loops.foreach_get("vertex_index", lv)
    uv = np.empty(len(lv) * 2, np.float32)
    w.uv_layers[0].data.foreach_get("uv", uv)
    v_ = uv[1::2]
    hi = np.full(n, -1e9)
    lo = np.full(n, 1e9)
    np.maximum.at(hi, lv, v_)
    np.minimum.at(lo, lv, v_)
    cut = near & (
        hi - lo > 0.02
    )  # the grain runs along each limb: where its length jumps, one limb ends on another
    ds = cKDTree(c[cut]).query(c, distance_upper_bound=0.3)[0].clip(0, 0.3) if cut.any() else np.full(n, 0.3)
    soft = np.exp(-((ds / 0.055) ** 2)) * near
    seam = np.exp(-((ds / 0.017) ** 2)) * near
    for _ in range(45):
        q = np.zeros((n, 3))
        k = np.zeros(n)
        np.add.at(q, e[:, 0], c[e[:, 1]])
        np.add.at(q, e[:, 1], c[e[:, 0]])
        np.add.at(k, e.ravel(), 1)
        c = c + (soft * 0.6)[:, None] * (q / np.maximum(k, 1)[:, None] - c)
    c = c.astype(np.float32)
    w.vertices.foreach_set("co", c.ravel())
    w.update()
    bm = bmesh.new()
    bm.from_mesh(w)
    bm.verts.ensure_lookup_table()
    T = BVHTree.FromBMesh(bm)
    r = np.zeros(n, np.float32)
    for i in np.nonzero(near)[0]:
        h = T.ray_cast(Vector(c[i] - no[i] * 0.002), Vector(-no[i]), 0.5)
        r[i] = h[3] / 2 if h[3] else 0.1
    f = (
        np.clip((r - 0.014) / 0.06, 0, 1)
        * np.clip((reach - np.linalg.norm(c - eye, axis=1)) / 0.4, 0, 1)
        * near
    )
    for _ in range(6):
        s = np.zeros(n)
        k = np.zeros(n)
        np.add.at(s, e[:, 0], f[e[:, 1]])
        np.add.at(s, e[:, 1], f[e[:, 0]])
        np.add.at(k, e.ravel(), 1)
        f = 0.5 * f + 0.5 * s / np.maximum(k, 1)
    f[~big] = 0
    L_ = bm.verts.layers.float.new("relief")
    S_ = bm.verts.layers.float.new("seam")
    for i in np.nonzero((f > 0) | (seam > 0.01))[0]:
        bm.verts[i][L_] = float(f[i])
        bm.verts[i][S_] = float(seam[i])
    E_ = [q for q in bm.edges if near[q.verts[0].index] and near[q.verts[1].index]]
    bmesh.ops.subdivide_edges(bm, edges=E_, cuts=cuts, use_grid_fill=True, smooth=0.0)
    bm.to_mesh(w)
    bm.free()
    w.polygons.foreach_set("use_smooth", np.ones(len(w.polygons), bool))
    w.update()
    m = w.materials[0]
    nt = m.node_tree
    N = nt.nodes
    L = nt.links
    b = next(x for x in N if x.type == "BSDF_PRINCIPLED")
    u = b.inputs["Normal"].links[0].from_node
    hs = u.inputs["Height"].links[0].from_socket
    at = N.new("ShaderNodeAttribute")
    at.attribute_name = "relief"
    sm = N.new("ShaderNodeAttribute")
    sm.attribute_name = "seam"
    crumb = speck(nt, 42.0, 5.0)
    sq = val(
        nt,
        "MINIMUM",
        val(nt, "MULTIPLY", sm.outputs["Fac"], val(nt, "ADD", 0.35, val(nt, "MULTIPLY", crumb, 1.6))),
        1.0,
    )
    ht = val(
        nt,
        "ADD",
        val(nt, "MULTIPLY", val(nt, "SUBTRACT", hs, 0.0085), val(nt, "SUBTRACT", 1.0, sq)),
        val(
            nt,
            "MULTIPLY",
            sq,
            val(nt, "ADD", 0.001, val(nt, "MULTIPLY", val(nt, "SUBTRACT", crumb, 0.5), 0.030)),
        ),
    )
    L.new(ht, u.inputs["Height"])
    col = b.inputs["Base Color"].links[0].from_socket
    L.new(tint(nt, col, val(nt, "MULTIPLY", sq, 0.75), (0.30, 0.27, 0.24)), b.inputs["Base Color"])
    d = N.new("ShaderNodeDisplacement")
    d.inputs["Midlevel"].default_value = 0
    d.inputs["Scale"].default_value = 1
    L.new(val(nt, "MULTIPLY", ht, val(nt, "MULTIPLY", at.outputs["Fac"], depth / 0.017)), d.inputs["Height"])
    out = next(x for x in N if x.type == "OUTPUT_MATERIAL")
    L.new(d.outputs[0], out.inputs["Displacement"])
    m.displacement_method = "DISPLACEMENT"
    u.inputs["Strength"].default_value = 0.55
    print(
        "RELIEF seams",
        int(cut.sum()),
        "verts",
        n,
        "to",
        len(w.vertices),
        "limb radius",
        np.round(np.percentile(r[near], [5, 50, 95]), 3),
        flush=True,
    )


def sungap(V, inner=0.02, outer=0.05, stay=0.03):
    """A ragged gap a few leaves wide where the walk looks up at the sun (20.6 to 24.3 s): without it the crown happened to hide the whole disc on most frames. About one leaf in a thousand goes; the branch the sun slips behind stays."""
    S = np.array([-0.40777, 0.70991, 0.57424])
    a = np.array([-1.95, 4.387, 1.58])
    b = np.array([-1.95, 4.445, 1.58])
    e = b - a
    e = e - S * (e @ S)
    L = np.linalg.norm(e)
    e /= L
    q = V.reshape(-1, 3) - a
    s = q @ S
    q = q - s[:, None] * S
    d = np.linalg.norm(q - np.clip(q @ e, 0, L)[:, None] * e, axis=1)
    d[s < 0.2] = 9
    d = d.reshape(len(V), -1).min(1)
    r = np.random.default_rng(5).random(len(V))
    k = r < np.clip((outer - d) / (outer - inner), 0, 1) * (1 - stay)
    print("SUNGAP", int(k.sum()), flush=True)
    return k


def silver(width=0.84, trans=0.46, length=0.86):
    """What tells an olive from below: grey-green leaves, paler underneath, narrow and of many sizes, dark in shade and glowing where the sun stands behind them; limbs bare near the middle; bark darker than the sky lets a camera show, with no blue in it.
    Two thinner, greyer crowns were tried first: closer to an olive in colour, but blind judges put them below the old tree and asked for its full crown with the darker bark.
    """
    from scipy.spatial import cKDTree
    from mathutils import noise as mn

    g = np.random.default_rng(21)
    w = bpy.data.objects["olive_wood"].data
    n = len(w.vertices)
    wc = np.empty(n * 3, np.float32)
    w.vertices.foreach_get("co", wc)
    wc = wc.reshape(-1, 3)
    e = np.empty(len(w.edges) * 2, np.int32)
    w.edges.foreach_get("vertices", e)
    e = e.reshape(-1, 2)
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components

    lab = connected_components(
        coo_matrix((np.ones(len(e), np.int8), (e[:, 0], e[:, 1])), (n, n)), directed=False
    )[1]
    big = np.bincount(lab)[lab] > 6000
    limb = cKDTree(wc[big][::3])
    print("LIMB", int(big.sum()), flush=True)
    joints(w)
    for o in [q for q in bpy.data.objects if q.name.split(".")[0] in ("olive_leaves", "olive_leaves2")]:
        me = o.data
        n = len(me.vertices)
        co = np.empty(n * 3, np.float32)
        me.vertices.foreach_get("co", co)
        co = co.reshape(-1, 3)
        nl = len(me.loops)
        lv = np.empty(nl, np.int32)
        me.loops.foreach_get("vertex_index", lv)
        st = np.empty(len(me.polygons), np.int32)
        me.polygons.foreach_get("loop_start", st)
        tot = np.empty(len(st), np.int32)
        me.polygons.foreach_get("loop_total", tot)
        a = lv[st]
        q = np.nonzero(
            (tot[:-5] == 4)
            & (tot[3:-2] == 4)
            & (tot[4:-1] == 3)
            & (tot[5:] == 3)
            & (a[1:-4] == a[:-5] + 1)
            & (a[2:-3] == a[:-5] + 3)
            & (a[4:-1] == a[:-5] + 6)
            & (lv[np.minimum(st[4:-1] + 2, nl - 1)] == a[:-5] + 9)
        )[0]
        b = a[q]
        k = len(b)
        I = b[:, None] + np.arange(10)
        V = co[I]
        o0 = V[:, 1:2].copy()
        m = V.copy()
        for r in range(3):
            m[:, r * 3 : r * 3 + 3] = V[:, r * 3 + 1][:, None]
        V = m + (V - m) * (width * g.uniform(0.8, 1.2, (k, 1, 1)))
        V = o0 + (V - o0) * np.clip(g.lognormal(0.04, 0.24, (k, 1, 1)), 0.55, 1.6) * length
        co[I] = V.astype(np.float32)
        me.vertices.foreach_set("co", co.ravel())
        d = limb.query(o0[:, 0])[0]
        cl = np.array(
            [
                mn.noise(Vector((float(x), float(y), float(z))) * 1.7)
                + 0.4 * mn.noise(Vector((float(x), float(y), float(z))) * 4.3)
                for x, y, z in o0[:, 0]
            ]
        )
        gone = ((0.085 - d) / 0.05 > g.random(k)) | (cl < -0.62 + g.normal(0, 0.02, k))
        gone |= sungap(V)
        dead = np.zeros(n, bool)
        dead[I[gone].ravel()] = True
        bm = bmesh.new()
        bm.from_mesh(me)
        bm.verts.ensure_lookup_table()
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if dead[v.index]], context="VERTS")
        bm.to_mesh(me)
        bm.free()
        me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), bool))
        me.update()
        print("OLIVE", o.name, k, "gone", int(gone.sum()), flush=True)
    m = bpy.data.materials["leaf_near"]
    nt = m.node_tree
    N = nt.nodes
    L = nt.links
    pr = next(x for x in N if x.type == "BSDF_PRINCIPLED")
    mx = next(x for x in N if x.type == "MIX_SHADER")
    mx.inputs[0].default_value = trans
    tr = next(x for x in N if x.type == "BSDF_TRANSLUCENT")
    hs = tr.inputs[0].links[0].from_node
    hs.inputs[7].default_value = (1.62, 1.86, 0.52, 1)
    src = pr.inputs["Base Color"].links[0].from_socket
    geo = N.new("ShaderNodeNewGeometry")
    bw = N.new("ShaderNodeRGBToBW")
    L.new(src, bw.inputs[0])
    lum = val(nt, "ADD", 0.62, val(nt, "MULTIPLY", bw.outputs[0], 3.2))
    c_ = N.new("ShaderNodeCombineColor")
    for i, v in enumerate((0.205, 0.235, 0.150)):
        L.new(val(nt, "MULTIPLY", lum, v), c_.inputs[i])
    grey = N.new("ShaderNodeMix")
    grey.data_type = "RGBA"
    grey.inputs[0].default_value = 0.15
    L.new(src, grey.inputs[6])
    L.new(
        math_(nt, "MULTIPLY", c_.outputs[0], (0.42, 0.44, 0.42)), grey.inputs[7]
    )  # the upper face: dull grey-green
    under = N.new("ShaderNodeMix")
    under.data_type = "RGBA"
    L.new(val(nt, "MULTIPLY", geo.outputs["Backfacing"], 0.22), under.inputs[0])
    L.new(grey.outputs[2], under.inputs[6])
    L.new(c_.outputs[0], under.inputs[7])
    L.new(under.outputs[2], pr.inputs["Base Color"])
    m = bpy.data.objects["olive_wood"].data.materials[0]
    nt = m.node_tree
    N = nt.nodes
    L = nt.links
    pr = next(x for x in N if x.type == "BSDF_PRINCIPLED")
    src = pr.inputs["Base Color"].links[0].from_socket
    h = N.new("ShaderNodeHueSaturation")
    h.inputs["Saturation"].default_value = 0.42
    h.inputs["Value"].default_value = 0.38
    L.new(src, h.inputs["Color"])
    L.new(math_(nt, "MULTIPLY", h.outputs[0], (1.10, 1.0, 0.82)), pr.inputs["Base Color"])
    relief()


def weather():
    """Ten summers outdoors: rain streaks from every ledge, soil splashed up the wall's foot, damp patches, a trowelled face."""
    ext = [o for o in bpy.data.collections["exterior"].objects if o.type == "MESH"]
    done = {}
    for base, tone, amt in (
        ("render", (0.66, 0.635, 0.59), 1.05),
        ("limestone", (0.82, 0.80, 0.76), 1.0),
        ("planter", (0.80, 0.76, 0.69), 1.0),
    ):
        m = bpy.data.materials.get(base)
        if not m:
            print("no", base)
            continue
        m = m.copy()
        m.name = base + "_old"
        nt = m.node_tree
        N = nt.nodes
        L = nt.links
        b = next(x for x in N if x.type == "BSDF_PRINCIPLED")
        g = N.new("ShaderNodeNewGeometry")
        s = N.new("ShaderNodeSeparateXYZ")
        L.new(g.outputs["Position"], s.inputs[0])
        z = s.outputs[2]
        st = math_(nt, "MULTIPLY", g.outputs["Position"], (9.0, 9.0, 0.42))
        sk = val(nt, "MAXIMUM", val(nt, "SUBTRACT", speck(nt, 1.6, 5.0, st), 0.47), 0.0)
        top = val(
            nt,
            "MAXIMUM",
            val(
                nt,
                "SUBTRACT",
                1.0,
                val(nt, "MULTIPLY", val(nt, "ABSOLUTE", val(nt, "SUBTRACT", 3.2, z)), 0.42),
            ),
            0.12,
        )
        streak = val(nt, "MULTIPLY", val(nt, "MULTIPLY", sk, top), 2.5)
        low = val(
            nt, "MAXIMUM", val(nt, "SUBTRACT", 1.0, val(nt, "MULTIPLY", val(nt, "ADD", z, 0.03), 3.1)), 0.0
        )
        sp = val(
            nt,
            "MULTIPLY",
            val(nt, "MULTIPLY", low, low),
            val(
                nt,
                "ADD",
                0.16,
                val(
                    nt,
                    "MULTIPLY",
                    val(nt, "MAXIMUM", val(nt, "SUBTRACT", speck(nt, 42.0, 6.0), 0.46), 0.0),
                    3.8,
                ),
            ),
        )
        blot = val(
            nt, "MULTIPLY", val(nt, "MAXIMUM", val(nt, "SUBTRACT", speck(nt, 1.1, 6.0), 0.50), 0.0), 1.1
        )
        d = val(nt, "MINIMUM", val(nt, "MULTIPLY", val(nt, "ADD", streak, blot), amt), 0.62)
        c = b.inputs["Base Color"].links[0].from_socket if b.inputs["Base Color"].links else None
        if c is None:
            q = N.new("ShaderNodeRGB")
            q.outputs[0].default_value = b.inputs["Base Color"].default_value
            c = q.outputs[0]
        for fac, col in (
            (1.0, (*tone, 1)),
            (d, (0.44, 0.41, 0.35, 1)),
            (val(nt, "MINIMUM", val(nt, "MULTIPLY", sp, amt), 0.75), (0.47, 0.35, 0.24, 1)),
        ):
            x = N.new("ShaderNodeMix")
            x.data_type = "RGBA"
            x.blend_type = "MULTIPLY"
            x.inputs[7].default_value = col
            if isinstance(fac, float):
                x.inputs[0].default_value = fac
            else:
                L.new(fac, x.inputs[0])
            L.new(c, x.inputs[6])
            c = x.outputs[2]
        if base == "render":
            old = b.inputs["Normal"].links[0].from_socket if b.inputs["Normal"].links else None
            for sc, de in ((300.0, 0.0007), (7.0, 0.0045)):
                u = N.new("ShaderNodeBump")
                u.inputs["Distance"].default_value = de
                L.new(speck(nt, sc, 3.0), u.inputs["Height"])
                if old:
                    L.new(old, u.inputs["Normal"])
                old = u.outputs[0]
            L.new(old, b.inputs["Normal"])
        L.new(c, b.inputs["Base Color"])
        for o in ext:
            if o.name.split(".")[0] == "paver":
                continue
            for i, k in enumerate(o.data.materials):
                if k and k.name == base:
                    o.data.materials[i] = m


def oven():
    """Clock, touch marks and a maker's plate on the oven glass, and the smears that daily use leaves on it."""
    B_ = {n: next(o for o in bpy.data.objects if o.name.split(".")[0] == n) for n in ("oven", "micro")}
    C = {n: [o.matrix_world @ Vector(c) for c in o.bound_box] for n, o in B_.items()}

    def smear(nt, b):
        g = nt.nodes.new("ShaderNodeNewGeometry")
        st = math_(nt, "MULTIPLY", g.outputs["Position"], (1.0, 1.0, 0.45))
        k = val(nt, "MAXIMUM", val(nt, "SUBTRACT", speck(nt, 7.0, 6.0, st), 0.50), 0.0)
        f = val(nt, "MAXIMUM", val(nt, "SUBTRACT", speck(nt, 60.0, 2.0), 0.62), 0.0)
        nt.links.new(
            val(
                nt,
                "MINIMUM",
                val(
                    nt, "ADD", 0.035, val(nt, "ADD", val(nt, "MULTIPLY", k, 1.5), val(nt, "MULTIPLY", f, 1.6))
                ),
                0.5,
            ),
            b.inputs["Roughness"],
        )

    own(["oven", "micro"], "black_glass", smear)

    def glow(name, c, e):
        m = bpy.data.materials.new(name)
        m.use_nodes = True
        b = m.node_tree.nodes["Principled BSDF"]
        b.inputs["Base Color"].default_value = (*c, 1)
        b.inputs["Roughness"].default_value = 0.4
        b.inputs["Emission Color"].default_value = (*c, 1)
        b.inputs["Emission Strength"].default_value = e
        return m

    clock = glow("ovenclock", (0.75, 0.9, 1.0), 0.10)
    ink = glow("ovenink", (0.42, 0.42, 0.42), 0.0)
    x0, x1 = min(q.x for q in C["micro"]), max(q.x for q in C["micro"])
    y = max(q.y for q in C["micro"]) + 0.0006
    z0 = min(q.z for q in C["micro"])
    zt = min(q.z for q in C["oven"])
    xm = (x0 + x1) / 2

    def text(t, x, z, size, m):
        c = bpy.data.curves.new("oventext", "FONT")
        c.body = t
        c.size = size
        c.align_x = "CENTER"
        c.materials.append(m)
        o = bpy.data.objects.new("oventext", c)
        bpy.data.collections["interior"].objects.link(o)
        o.matrix_world = (
            Matrix.Translation((x, y, z))
            @ Matrix.Rotation(math.pi, 4, "Z")
            @ Matrix.Rotation(math.pi / 2, 4, "X")
        )

    text("16:36", xm, z0 + 0.022, 0.017, clock)
    for i, t in enumerate(("I", "-", "+", "o", "=", ">")):
        text(t, xm + (0.10 + 0.034 * (i % 3)) * (1 if i < 3 else -1), z0 + 0.024, 0.011, ink)
    text("LINEA 60", xm, zt + 0.028, 0.012, ink)


def tidy():
    """Red wine is nearly black in a full bottle; stools are never left square to the bench."""
    m = bpy.data.materials.get("wine_bottles_01_wine_light_red")
    for n in (m.node_tree.nodes if m else []):
        if n.type == "BSDF_PRINCIPLED":
            n.inputs["Base Color"].default_value = (0.16, 0.010, 0.008, 1)
            n.inputs["Roughness"].default_value = 0.03
        if n.type == "VOLUME_ABSORPTION":
            n.inputs["Density"].default_value = 420.0
    g = random.Random(5)
    st = [o for o in bpy.data.objects if o.type == "MESH" and o.name.startswith("stool")]
    bpy.context.view_layer.update()
    print("STOOLS", len(st), flush=True)
    at = [Vector(P(x, 0, z)) for x, z in ((2.52, 3.97), (3.27, 4.02), (4.06, 3.93))]
    mv = [
        Matrix.Translation(c + Vector((g.uniform(-0.06, 0.06), g.uniform(-0.02, 0.09), 0)))
        @ Matrix.Rotation(g.uniform(0, 6.28), 4, "Z")
        @ Matrix.Translation(-c)
        for c in at
    ]
    for o in st:  # seat, pad, legs and ring of one stool move together
        q = sum((o.matrix_world @ Vector(c) for c in o.bound_box), Vector()) / 8
        k = min(range(3), key=lambda i: (at[i].xy - q.xy).length)
        o.matrix_world = mv[k] @ o.matrix_world


def understory():
    """What makes a bed read as planted years ago: eleven more kinds of plant in drifts, filling the ground between the shrubs, over bark chips and sticks."""
    from house import append
    from garden import lawnH, bedf

    g = np.random.default_rng(77)
    C = bpy.data.collections["exterior"]
    src = {}
    kinds = dict(
        ra=("wild_rooibos_bush", "wild_rooibos_bush_e"),
        rb=("wild_rooibos_bush", "wild_rooibos_bush_d"),
        rc=("wild_rooibos_bush", "wild_rooibos_bush_c"),
        oa=("othonna_cerarioides", "othonna_cerarioides_g_LOD0"),
        ob=("othonna_cerarioides", "othonna_cerarioides_f_LOD0"),
        oc=("othonna_cerarioides", "othonna_cerarioides_e_LOD0"),
        pa=("periwinkle_plant", "periwinkle_plant_06_LOD0"),
        pb=("periwinkle_plant", "periwinkle_plant_05_LOD0"),
        ga=("flower_gazania", "flower_gazania_h_LOD0"),
        so=("shrub_sorrel_01", "shrub_sorrel_01_k"),
        sp=("shrub_sorrel_01", "shrub_sorrel_01_d"),
        ca=("bark_debris_01", "bark_debris_01_a_LOD0"),
        cb=("bark_debris_01", "bark_debris_01_c_LOD0"),
        cc=("bark_debris_01", "bark_debris_01_d_LOD0"),
        sa=("dry_branches_medium_01", "dry_branches_medium_01_a"),
        sb=("dry_branches_medium_01", "dry_branches_medium_01_c"),
    )
    for n, (k, o) in kinds.items():
        try:
            append(k, (0, 0, 0), 0, 1.0, group="exterior", only=o, name="und_" + n)
            q = next(q for q in bpy.data.objects if q.name.startswith("und_" + n))
            src[n] = q.data
            print("und", n, [round(v, 2) for v in q.dimensions], len(q.data.polygons), flush=True)
            bpy.data.objects.remove(q)
        except Exception as e:
            print("und missing", n, e, flush=True)
    inbed = lambda x, z: bedf(x, z) and z > -10.35 and abs(x) < 6.9

    def put(n, x, z, s, sink=0.02, tilt=0.0):
        o = bpy.data.objects.new("und", src[n])
        C.objects.link(o)
        o.matrix_world = (
            Matrix.Translation(P(x, lawnH(x, z) - sink, z))
            @ Matrix.Rotation(g.uniform(0, 6.28), 4, "Z")
            @ Matrix.Rotation(g.normal(0, tilt + 1e-4), 4, "X")
            @ Matrix.Diagonal(
                (s * g.uniform(0.88, 1.14), s * g.uniform(0.88, 1.14), s * g.uniform(0.85, 1.15), 1)
            )
        )

    # plants grow in drifts: a kind holds a stretch of the bed, then hands over raggedly to the next
    for ks, num, size in (
        (("ra", "rb", "rc"), 7, (0.9, 1.5)),
        (("oa", "ob", "oc"), 6, (0.6, 1.1)),
        (("pa", "pb"), 8, (0.9, 1.5)),
        (("ga",), 4, (0.9, 1.3)),
        (("so", "sp"), 7, (1.0, 1.7)),
    ):
        ks = [k for k in ks if k in src]
        for _ in range(num if ks else 0):
            for t in range(200):
                cx, cz = g.uniform(-6.7, 6.7), g.uniform(-10.2, -3.4)
                if inbed(cx, cz):
                    break
            for _ in range(int(g.integers(5, 12))):
                x, z = cx + g.normal(0, 0.42), cz + g.normal(0, 0.26)
                if inbed(x, z):
                    put(ks[int(g.integers(len(ks)))], x, z, g.uniform(*size), tilt=0.1)
    ch = [k for k in ("ca", "cb", "cc") if k in src]
    st = [k for k in ("sa", "sb") if k in src]
    n = 0
    for _ in range(24000):
        x, z = g.uniform(-6.9, 6.9), g.uniform(-10.3, -3.2)
        if n < 2600 and inbed(x, z) and ch:
            put(ch[int(g.integers(len(ch)))], x, z, g.uniform(0.10, 0.30), 0.002, 0.15)
            n += 1
    for _ in range(300):
        x, z = g.uniform(-6.9, 6.9), g.uniform(-10.3, -3.2)
        if st and inbed(x, z) and g.random() < 0.25:
            put(st[int(g.integers(len(st)))], x, z, g.uniform(0.3, 0.6), 0, 0.08)


def wear():
    """Use that belongs to a surface: cupboard fronts a hair out of line and hung by hand, a greasy sheen where people push them, dry dusty render
    outside, and linen with slubs, a doubled hem and stitched edges that let less light through."""
    g = np.random.default_rng(31)
    for o in bpy.data.objects:
        n = o.name.split(".")[0]
        if n not in ("front", "cz_front"):
            continue
        c = sum((o.matrix_world @ Vector(q) for q in o.bound_box), Vector()) / 8
        dw = g.normal(0, 0.0009)
        o.matrix_world = (
            Matrix.Translation(c + Vector((g.normal(0, 0.0007), g.normal(0, 0.0011), dw)))
            @ Matrix.Rotation(g.normal(0, 0.0016), 4, "Y")
            @ Matrix.Rotation(g.normal(0, 0.0022), 4, "Z")
            @ Matrix.Rotation(g.normal(0, 0.0012), 4, "X")
            @ Matrix.Translation(-c)
            @ o.matrix_world
        )
        a = o.data.color_attributes.get("tint")
        if a:
            q = np.empty(len(a.data) * 4, np.float32)
            a.data.foreach_get("color", q)
            q = q.reshape(-1, 4)
            q[:, :3] *= np.array([1, 1 - abs(g.normal(0, 0.02)), 1 - abs(g.normal(0, 0.04))]) * g.uniform(
                0.965, 1.035
            )
            q[:, :3] = np.mean(q[:, :3]) + (q[:, :3] - np.mean(q[:, :3])) * 0.6
            a.data.foreach_set("color", q.ravel())
    nt, N, L, b, mix = nodes("oak_cab")
    r = b.inputs["Roughness"]
    old = r.links[0].from_socket if r.links else r.default_value
    greasy = val(nt, "MULTIPLY", val(nt, "MAXIMUM", val(nt, "SUBTRACT", speck(nt, 5.5, 5.0), 0.52), 0.0), 0.9)
    wiped = val(
        nt,
        "MULTIPLY",
        val(
            nt,
            "SUBTRACT",
            speck(
                nt,
                1.0,
                5.0,
                math_(nt, "MULTIPLY", N.new("ShaderNodeNewGeometry").outputs["Position"], (3.0, 3.0, 26.0)),
            ),
            0.5,
        ),
        0.22,
    )
    L.new(val(nt, "MAXIMUM", val(nt, "ADD", val(nt, "SUBTRACT", old, greasy), wiped), 0.22), r)
    nt = bpy.data.materials["sheer"].node_tree
    N = nt.nodes
    L = nt.links
    e = next(
        x
        for x in N
        if x.type == "MIX_SHADER" and any(l.from_node.type == "BSDF_TRANSPARENT" for l in x.inputs[1].links)
    )
    f = e.inputs[0].links[0].from_socket
    u = N.new("ShaderNodeUVMap")
    xy = N.new("ShaderNodeSeparateXYZ")
    L.new(u.outputs[0], xy.inputs[0])
    weft = speck(nt, 1.0, 2.0, math_(nt, "MULTIPLY", u.outputs[0], (5.0, 420.0, 1.0)))
    warp = speck(nt, 1.0, 2.0, math_(nt, "MULTIPLY", u.outputs[0], (420.0, 4.0, 1.0)))
    slub = val(
        nt,
        "MULTIPLY",
        val(
            nt,
            "ADD",
            val(nt, "MAXIMUM", val(nt, "SUBTRACT", weft, 0.60), 0.0),
            val(nt, "MAXIMUM", val(nt, "SUBTRACT", warp, 0.62), 0.0),
        ),
        2.2,
    )
    up = val(nt, "SUBTRACT", 2.655, xy.outputs[1])
    hem = val(
        nt,
        "ADD",
        val(nt, "LESS_THAN", up, 0.11),
        val(
            nt, "ADD", val(nt, "LESS_THAN", xy.outputs[0], 0.03), val(nt, "GREATER_THAN", xy.outputs[0], 2.02)
        ),
    )
    stitch = val(nt, "LESS_THAN", val(nt, "ABSOLUTE", val(nt, "SUBTRACT", up, 0.108)), 0.0016)
    base = val(nt, "SUBTRACT", val(nt, "ADD", f, slub), 0.30)
    L.new(
        val(
            nt,
            "MINIMUM",
            val(
                nt,
                "MAXIMUM",
                val(
                    nt,
                    "ADD",
                    val(nt, "ADD", base, val(nt, "MULTIPLY", hem, 0.22)),
                    val(nt, "MULTIPLY", stitch, 0.3),
                ),
                0.2,
            ),
            0.985,
        ),
        e.inputs[0],
    )


def scans():
    """Stone, paving and the outside wall wear scans of the real thing. Paving slabs each take another part of the stone."""
    img = lambda n, srgb: (
        lambda i: (setattr(i.colorspace_settings, "name", "sRGB" if srgb else "Non-Color"), i)[1]
    )(bpy.data.images.load(T + n + ".png", check_existing=True))
    for k, a in (("travertine", "slab"), ("render_old", "wall"), ("paving", "slab")):
        m = bpy.data.materials.get(k)
        if not m:
            print("no", k)
            continue
        nt = m.node_tree
        L = nt.links
        for x in [x for x in nt.nodes if x.type == "TEX_IMAGE"]:
            x.image = img(
                a + ("_a" if x.image.colorspace_settings.name == "sRGB" else "_n"),
                x.image.colorspace_settings.name == "sRGB",
            )
            x.interpolation = "Cubic"
            v = x.inputs[0]
            src = v.links[0].from_socket if v.links else None
            if src is None:
                u = nt.nodes.new("ShaderNodeUVMap")
                src = u.outputs[0]
            if k == "paving":
                r = nt.nodes.new("ShaderNodeObjectInfo")
                w = nt.nodes.new("ShaderNodeTexWhiteNoise")
                w.noise_dimensions = "1D"
                L.new(r.outputs["Random"], w.inputs["W"])
                src = math_(nt, "ADD", src, w.outputs["Color"])
            if a == "wall":
                src = math_(nt, "MULTIPLY", src, (0.8, 0.8, 1.0))
            L.new(src, v)


def steelwork():
    """A pergola is put together: base plates with bolts, butt joints, weld beads, a film of dust on top and rust-brown drips; slats that have moved."""
    g = random.Random(17)
    ob = [o for o in bpy.data.objects if o.name.split(".")[0] in ("pg_post", "pg_beam", "pg_f")]
    ex = bpy.data.collections["exterior"]
    for o in [
        o
        for o in bpy.data.objects
        if o.name.split(".")[0] == "slat" and o.users_collection and o.users_collection[0].name == "exterior"
    ]:
        c = sum((o.matrix_world @ Vector(q) for q in o.bound_box), Vector()) / 8
        if c.z < 2.3:
            continue
        o.matrix_world = (
            Matrix.Translation(c + Vector((g.gauss(0, 0.004), g.gauss(0, 0.0008), 0)))
            @ Matrix.Rotation(g.gauss(0, 0.0006), 4, "Z")
            @ Matrix.Rotation(g.gauss(0, 0.004), 4, "X")
            @ Matrix.Translation(-c)
            @ o.matrix_world
        )
    m = bpy.data.materials["alu_dark"].copy()
    m.name = "steel_out"
    nt = m.node_tree
    N = nt.nodes
    L = nt.links
    b = next(x for x in N if x.type == "BSDF_PRINCIPLED")
    c = b.inputs["Base Color"].links[0].from_socket if b.inputs["Base Color"].links else None
    if c is None:
        q = N.new("ShaderNodeRGB")
        q.outputs[0].default_value = b.inputs["Base Color"].default_value
        c = q.outputs[0]
    P0 = N.new("ShaderNodeNewGeometry").outputs["Position"]
    dust = val(
        nt,
        "MINIMUM",
        val(
            nt,
            "MAXIMUM",
            val(
                nt,
                "MULTIPLY",
                val(nt, "SUBTRACT", speck(nt, 6.0, 8.0, math_(nt, "MULTIPLY", P0, (1.0, 1.0, 0.35))), 0.47),
                2.2,
            ),
            0.05,
        ),
        0.55,
    )
    drip = val(
        nt,
        "MINIMUM",
        val(
            nt,
            "MAXIMUM",
            val(
                nt,
                "MULTIPLY",
                val(nt, "SUBTRACT", speck(nt, 1.0, 5.0, math_(nt, "MULTIPLY", P0, (34.0, 34.0, 1.4))), 0.62),
                3.0,
            ),
            0.0,
        ),
        0.4,
    )
    for f, k, k_ in ((dust, (0.23, 0.205, 0.17, 1), 0.30), (drip, (0.30, 0.27, 0.22, 1), 0.10)):
        x = N.new("ShaderNodeMix")
        x.data_type = "RGBA"
        x.inputs[7].default_value = k
        L.new(val(nt, "MULTIPLY", f, k_), x.inputs[0])
        L.new(c, x.inputs[6])
        c = x.outputs[2]
    L.new(c, b.inputs["Base Color"])
    L.new(val(nt, "ADD", 0.42, val(nt, "MULTIPLY", dust, 0.6)), b.inputs["Roughness"])
    u = N.new("ShaderNodeBump")
    u.inputs["Distance"].default_value = 0.0009
    L.new(speck(nt, 2.6, 2.0), u.inputs["Height"])
    L.new(u.outputs[0], b.inputs["Normal"])
    for o in bpy.data.objects:
        if o.name.split(".")[0] in ("pg_post", "pg_beam", "pg_f", "eave_f", "eave_s"):
            for i in range(len(o.data.materials)):
                o.data.materials[i] = m

    def bolt(x, y, z, ax):
        me = bpy.data.meshes.new("bolt")
        bm = bmesh.new()
        bmesh.ops.create_cone(bm, cap_ends=True, segments=6, radius1=0.0085, radius2=0.0078, depth=0.007)
        bm.to_mesh(me)
        bm.free()
        me.materials.append(m)
        o = bpy.data.objects.new("bolt", me)
        ex.objects.link(o)
        o.matrix_world = (
            Matrix.Translation(P(x, y, z))
            @ (
                Matrix.Rotation(1.5708, 4, "X")
                if ax == "z"
                else Matrix.Rotation(1.5708, 4, "Y") if ax == "x" else Matrix()
            )
            @ Matrix.Rotation(g.uniform(0, 1), 4, "Z")
        )

    for x in (3.7, 6.7):
        (
            box("pg_plate", (x - 0.09, -0.02, -2.89), (x + 0.09, -0.011, -2.71), "alu_dark", bev=0.001)
            if False
            else None
        )
        me = bpy.data.meshes.new("pg_plate")
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0)
        bm.to_mesh(me)
        bm.free()
        me.materials.append(m)
        o = bpy.data.objects.new("pg_plate", me)
        ex.objects.link(o)
        o.matrix_world = Matrix.Translation(P(x, -0.015, -2.80)) @ Matrix.Diagonal((0.20, 0.20, 0.009, 1))
        for a in (-0.08, 0.08):
            for q in (-0.08, 0.08):
                bolt(x + a, -0.007, -2.80 + q, "y")
        for y in (2.455, 2.525):
            bolt(x - 0.029, y, -2.80, "x")
            bolt(x + (0.03 if x < 5 else -0.03), y, -2.853, "z")
    for x in (4.72, 5.70):  # the long front beam is two lengths and a splice plate
        me = bpy.data.meshes.new("pg_splice")
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0)
        bm.to_mesh(me)
        bm.free()
        me.materials.append(m)
        o = bpy.data.objects.new("pg_splice", me)
        if x < 5:
            ex.objects.link(o)
            o.matrix_world = Matrix.Translation(P(5.21, 2.49, -2.853)) @ Matrix.Diagonal(
                (0.16, 0.005, 0.10, 1)
            )
            [bolt(5.21 + a, 2.49 + q, -2.858, "z") for a in (-0.05, 0.05) for q in (-0.03, 0.03)]


def neighbours():
    """Beyond every suburban fence there is somebody else: a corrugated roof with its gutter, vent and aerial, and a power pole with sagging wires."""
    M = bpy.data.materials
    C = bpy.data.collections["exterior"]

    def mat(n, c, r):
        m = M.new(n)
        m.use_nodes = True
        nt = m.node_tree
        b = nt.nodes["Principled BSDF"]
        k = val(nt, "ADD", 0.80, val(nt, "MULTIPLY", speck(nt, 2.3, 6.0), 0.4))
        q = nt.nodes.new("ShaderNodeCombineColor")
        [nt.links.new(val(nt, "MULTIPLY", k, c[i]), q.inputs[i]) for i in range(3)]
        nt.links.new(q.outputs[0], b.inputs["Base Color"])
        b.inputs["Roughness"].default_value = r
        return m

    roof = mat("nb_roof", (0.30, 0.31, 0.31), 0.48)
    wall = mat("nb_wall", (0.33, 0.28, 0.22), 0.9)
    wood = mat("nb_pole", (0.20, 0.16, 0.125), 0.9)
    wire = mat("nb_wire", (0.03, 0.03, 0.03), 0.6)

    def mesh(n, V, F, m, smooth=False):
        me = bpy.data.meshes.new(n)
        me.from_pydata([tuple(P(*map(float, v))) for v in V], [], F)
        me.materials.append(m)
        me.polygons.foreach_set("use_smooth", [smooth] * len(F))
        C.objects.link(bpy.data.objects.new(n, me))

    def house_(
        x0, x1, z0, z1, e, rh
    ):  # the ridge runs along x; e is the height of the eaves, rh of the ridge
        zm = (z0 + z1) / 2
        n = int((x1 - x0) / 0.019)
        for a in (z1, z0):
            V = []
            for i in range(n + 1):
                x = x0 + (x1 - x0) * i / n
                w = 0.0085 * math.sin(i * 1.5708)
                V += [(x, e + w, a), (x, rh + w, zm)]
            mesh("nb_roof", V, [(2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1) for i in range(n)], roof, True)
        q = [
            (x0 + 0.45, -0.5, z1 - 0.45),
            (x1 - 0.45, -0.5, z1 - 0.45),
            (x1 - 0.45, e + 0.05, z1 - 0.45),
            (x0 + 0.45, e + 0.05, z1 - 0.45),
        ]
        mesh("nb_wall", q, [(0, 1, 2, 3)], wall)
        for x in (x0 + 0.45, x1 - 0.45):
            mesh(
                "nb_gable",
                [
                    (x, -0.5, z1 - 0.45),
                    (x, -0.5, z0 + 0.45),
                    (x, e + 0.05, z0 + 0.45),
                    (x, rh - 0.02, zm),
                    (x, e + 0.05, z1 - 0.45),
                ],
                [(0, 1, 2, 3, 4)],
                wall,
            )
        mesh(
            "nb_gutter",
            [
                (x0, e - 0.09, z1 + 0.02),
                (x1, e - 0.09, z1 + 0.02),
                (x1, e + 0.015, z1 + 0.09),
                (x0, e + 0.015, z1 + 0.09),
            ],
            [(0, 1, 2, 3)],
            wall,
        )

    house_(9.4, 21.0, -13.5, -5.2, 2.55, 4.15)
    house_(-19.0, -9.6, -20.0, -11.5, 2.6, 4.4)
    house_(-5.5, 7.5, -34.0, -25.0, 2.7, 4.6)

    def tube(a, b, r, m, sag=0.0, n=1, k=8):
        a, b = np.array(a, float), np.array(b, float)
        d = (b - a) / np.linalg.norm(b - a)
        u = np.cross(d, (0, 1, 0) if abs(d[1]) < 0.9 else (1, 0, 0))
        u /= np.linalg.norm(u)
        v = np.cross(d, u)
        V = []
        for i in range(n + 1):
            t = i / n
            c = a + (b - a) * t
            c[1] -= sag * 4 * t * (1 - t)
            V += [
                tuple(c + r * (math.cos(6.2832 * j / k) * u + math.sin(6.2832 * j / k) * v)) for j in range(k)
            ]
        mesh(
            "nb_tube",
            V,
            [
                (i * k + j, i * k + (j + 1) % k, (i + 1) * k + (j + 1) % k, (i + 1) * k + j)
                for i in range(n)
                for j in range(k)
            ],
            m,
            True,
        )

    px, pz = 8.3, -23.0
    tube((px, -0.5, pz), (px + 0.10, 8.6, pz), 0.15, wood)
    tube((px - 1.05, 8.05, pz + 0.17), (px + 1.15, 8.10, pz + 0.17), 0.055, wood, k=4)
    for i, o in enumerate((-0.95, -0.4, 0.45, 1.0)):
        tube((px + o, 8.18, pz + 0.17), (px + o - 46, 8.7 + 0.1 * i, pz - 6), 0.011, wire, 1.1, 30, 5)
        tube((px + o, 8.18, pz + 0.17), (px + o + 34, 8.4, pz + 9), 0.011, wire, 0.9, 24, 5)
    tube((px + 0.1, 7.6, pz), (12.0, 3.9, -10.0), 0.012, wire, 0.5, 20, 5)
    tube((14.1, 3.6, -9.4), (14.1, 5.7, -9.4), 0.018, wire)
    [
        tube((13.6 + 0.02 * i, 5.55 - 0.13 * i, -9.4), (14.6 - 0.02 * i, 5.55 - 0.13 * i, -9.4), 0.006, wire)
        for i in range(5)
    ]
    tube((11.3, 3.0, -8.0), (11.3, 4.05, -8.0), 0.05, wall)


def wet():
    nt, N, L, b, mix = nodes("travertine")
    r = b.inputs["Roughness"]
    old = r.links[0].from_socket if r.links else r.default_value
    L.new(
        val(
            nt,
            "MAXIMUM",
            val(nt, "ADD", old, val(nt, "MULTIPLY", val(nt, "SUBTRACT", speck(nt, 6.0, 6.0), 0.5), 0.55)),
            0.16,
        ),
        r,
    )
    g = random.Random(8)
    for i in range(9):
        x, z = 3.36 + g.gauss(0.05, 0.22), 5.0 + abs(g.gauss(0.03, 0.05))
        q = g.uniform(0.004, 0.011)
        stain(f"drop{i}", (x, 0.9203, z), q * 0.55, q, (0.20, 0.17, 0.13), 0.30, 20 + i)
    stain("glassring", (3.95, 0.9203, 4.28), 0.0315, 0.0345, (0.16, 0.10, 0.07), 0.30, 41)


def prints():
    """Printed paper labels, made up, for the bottles that had bars where words should be."""
    from PIL import Image, ImageDraw, ImageFont

    F = lambda s: ImageFont.load_default(s)

    def lab(n, lines, bg, ink, W=900, H=460):
        i = Image.new("RGB", (W, H), bg)
        d = ImageDraw.Draw(i)
        d.rectangle((26, 26, W - 26, H - 26), outline=ink, width=3)
        y = 54
        for t, z in lines:
            w = d.textlength(t, font=F(z))
            d.text(((W - w) / 2, y), t, font=F(z), fill=ink)
            y += int(z * 1.28)
        p = T + n + ".png"
        i.save(p)
        m = bpy.data.materials.new(n)
        m.use_nodes = True
        nt = m.node_tree
        b = nt.nodes["Principled BSDF"]
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = bpy.data.images.load(p, check_existing=True)
        nt.links.new(t.outputs[0], b.inputs["Base Color"])
        b.inputs["Roughness"].default_value = 0.62
        return m

    small = [
        ("Aqua. Glycerin. Olea europaea oil. Citrus peel oil.", 26),
        ("Rinse well. Keep out of eyes. 500 mL", 26),
    ]
    A = lab(
        "label_soap",
        [("marri & salt", 104), ("HAND WASH", 46), ("lemon myrtle, olive leaf", 38)] + small,
        (226, 220, 205),
        (44, 42, 38),
    )
    B2 = lab(
        "label_oil",
        [
            ("TOODYAY ROAD", 84),
            ("extra virgin olive oil", 56),
            ("cold pressed, single grove", 38),
            ("Harvest: May     500 mL", 34),
        ],
        (214, 205, 178),
        (52, 58, 34),
    )
    for o in [o for o in bpy.data.objects if o.name.startswith("lv_label")]:
        bpy.data.objects.remove(o)

    def on(at, r, y0, y1, a0, a1, m):
        o = grid(
            "lv_label",
            48,
            8,
            lambda u, v: (
                at[0] + (r + 0.0004) * math.cos(a0 + (a1 - a0) * u),
                y0 + (y1 - y0) * v,
                at[1] + (r + 0.0004) * math.sin(a0 + (a1 - a0) * u),
            ),
            lambda u, v: (1 - u, v),
            "paper",
            "interior",
        )
        o.data.materials.clear()
        o.data.materials.append(m)

    on((3.80, 4.94), 0.033, 0.945, 1.010, 2.2, 4.9, A)
    on((2.98, 6.82), 0.034, 0.945, 1.025, -3.0, -0.9, B2)


def mend():
    """Things a person would notice are wrong: how the oven bar is fixed, the tap's bend, the pot's rim, where the pergola lands, who sits where."""
    from house import append

    D = lambda *n: [
        bpy.data.objects.remove(o) for o in [o for o in bpy.data.objects if o.name.split(".")[0] in n]
    ]
    bpy.context.view_layer.update()
    o = next(o for o in bpy.data.objects if o.name.split(".")[0] == "oven_h")
    q = [o.matrix_world @ v.co for v in o.data.vertices]
    x0, x1 = min(v.x for v in q), max(v.x for v in q)
    y = max(-v.y for v in q)
    zf = y
    h = 1.15
    bar = zf - 0.0415
    print("oven bar", x0, x1, min(-v.y for v in q), y)
    D("oven_h")
    tube(
        "oven_h",
        [(x0 - 0.01, h, bar), (x0 + 0.004, h, bar), (x1 - 0.004, h, bar), (x1 + 0.01, h, bar)],
        0.0068,
        "brushed",
        n=32,
    )
    [
        lathe(
            "oven_hc",
            [(0, -0.0002), (0.0068, -0.0002), (0.0068, 0.0012), (0, 0.0012)],
            (0, 0, 0),
            "brushed",
            n=32,
        ).__setattr__(
            "matrix_world", Matrix.Translation(P(x, h, bar)) @ Matrix.Rotation(sg * math.pi / 2, 4, "Y")
        )
        for x, sg in ((x0 - 0.01, -1), (x1 + 0.01, 1))
    ]
    for x in (x0 + 0.004, x1 - 0.004):
        tube("oven_hs", [(x, h, bar), (x, h, bar + 0.02), (x, h, zf + 0.004)], 0.0058, "brushed", n=28)
    D("tap", "tap_lv")
    x, z = 3.36, 4.975
    m = bpy.data.materials["brushed"].copy()
    m.name = "brushed_tap"
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    for k in ("Normal", "Roughness"):
        for l in list(b.inputs[k].links):
            m.node_tree.links.remove(l)
    b.inputs["Roughness"].default_value = 0.27
    tube(
        "tap",
        [(x, 0.96, z), (x, 1.05, z), (x, 1.14, z), (x, 1.20, z)]
        + [
            (x, 1.22 + 0.10 * math.sin(a), z - 0.10 + 0.10 * math.cos(a))
            for a in [i * math.pi / 48 for i in range(0, 49)]
        ]
        + [(x, 1.19, z - 0.20), (x, 1.165, z - 0.20)],
        0.0115,
        "brushed",
        n=48,
    )
    tube(
        "tap_lv",
        [(x + 0.010, 0.985, z), (x + 0.03, 0.990, z), (x + 0.06, 1.000, z), (x + 0.095, 1.016, z)],
        0.0042,
        "brushed",
        n=24,
    )
    for o in bpy.data.objects:
        if o.name.split(".")[0] in ("tap", "tap_lv", "tap_base"):
            o.data.materials[0] = m
    D("trk_br")
    # the far beam stands on a back post of its own
    s = bpy.data.materials["steel_out"]
    for n_, a, c in (
        ("pg_post", (6.65, -0.02, -0.40), (6.75, 2.42, -0.30)),
        ("pg_plate", (6.60, -0.02, -0.45), (6.80, -0.0105, -0.25)),
    ):
        box(n_, a, c, "alu_dark", "exterior", bev=0.003)
    for o in bpy.data.objects:
        if o.name.split(".")[0] in ("pg_post", "pg_plate"):
            o.data.materials[0] = s
    # the house plant sits down inside its pot
    for o in [o for o in bpy.data.objects if o.name.split(".")[0] == "plant_a"]:
        I = o.matrix_world.inverted()
        c = P(-4.93, 0, 0.95)
        for v in o.data.vertices:
            w_ = o.matrix_world @ v.co
            r_ = math.hypot(w_.x - c.x, w_.y - c.y)
            if w_.z < 0.52 and r_ > 0.232 and w_.z < 0.47 + 0.4 * max(0, r_ - 0.40):
                k_ = 0.232 / r_
                w_.x = c.x + (w_.x - c.x) * k_
                w_.y = c.y + (w_.y - c.y) * k_
                w_.z = min(w_.z, 0.435)
                v.co = I @ w_
        w = [o.matrix_world @ v.co for v in o.data.vertices]
        print(
            "PLANT",
            o.name,
            len(w),
            [k.name for k in o.data.materials if k],
            [
                round(v, 2)
                for v in (min(v.x for v in w), max(v.x for v in w), min(v.z for v in w), max(v.z for v in w))
            ],
            flush=True,
        )
    for o in [o for o in bpy.data.objects if o.name.startswith("us_uke")]:
        o.matrix_world = Matrix.Translation(P(0, 0, 0.98)) @ o.matrix_world
    for m in [m for m in bpy.data.materials if m.name.startswith("fence") and m.use_nodes]:
        nt = m.node_tree
        b = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if b and b.inputs["Base Color"].links:
            nt.links.new(
                math_(nt, "MULTIPLY", b.inputs["Base Color"].links[0].from_socket, (1.08, 0.98, 0.84)),
                b.inputs["Base Color"],
            )
            print("FENCE", m.name)
    # a place to read by the window instead of a line of things along the wall
    for o in [
        o
        for o in bpy.data.objects
        if o.name.split(".")[0] in ("lv_boot", "lv_gloves", "lv_can", "us_box", "us_ball", "lv_basket")
    ]:
        bpy.data.objects.remove(o)
    append("mid_century_lounge_chair", (4.32, 0, 1.95), 1.30 - math.pi, norm=0.84, name="us_chair")
    append("folding_wooden_stool", (4.98, 0, 2.62), 0.35, norm=0.46, name="us_side")
    append("wicker_basket_02", (5.20, 0, 3.30), 0.4, 1.6, only="wicker_basket_02_base", name="lv_basket")
    append("throw_pillows_01", (4.40, 0.40, 1.93), 1.9, 0.8, name="us_cush") if False else None
    append("tea_set_01", (5.03, 0.462, 2.58), 2.2, 0.9, only="tea_set_01_cup_small_01", name="us_cup")
    append("binder_notebook", (4.93, 0.462, 2.69), 0.7, 0.8, only="binder_notebook", name="us_book")
    lamp()
    q = next(o for o in bpy.data.objects if o.name.split(".")[0] == "rug_woven")
    w = [q.matrix_world @ Vector(c) for c in q.bound_box]
    lo = Vector([min(c[i] for c in w) for i in range(3)])
    hi = Vector([max(c[i] for c in w) for i in range(3)])
    c = (lo + hi) / 2
    L_ = hi - lo
    r = q.copy()
    r.name = "us_mat"
    bpy.data.collections["interior"].objects.link(r)
    fx, fy = (1.6 / L_.x, 2.15 / L_.y)
    r.matrix_world = (
        Matrix.Translation(P(4.35, 0, 2.02))
        @ Matrix.Rotation(0.09, 4, "Z")
        @ Matrix.Diagonal((fx, fy, 0.8, 1))
        @ Matrix.Translation((-c.x, -c.y, -lo.z))
        @ q.matrix_world
    )
    r.data = q.data.copy()
    bpy.context.view_layer.update()
    MI = r.matrix_world.inverted()
    bm = bmesh.new()
    bm.from_mesh(r.data)
    K_ = Matrix.Translation(P(4.35, 0, 2.02)) @ Matrix.Rotation(0.09, 4, "Z")
    for co_, no_ in (
        ((0.775, 0, 0), (1, 0.006, 0)),
        ((-0.775, 0, 0), (-1, 0.004, 0)),
        ((0, 1.05, 0), (0.005, 1, 0)),
        ((0, -1.05, 0), (-0.007, -1, 0)),
    ):
        bmesh.ops.bisect_plane(
            bm,
            geom=bm.verts[:] + bm.edges[:] + bm.faces[:],
            plane_co=MI @ (K_ @ Vector(co_)),
            plane_no=(r.matrix_world.transposed().to_3x3() @ (K_.to_3x3() @ Vector(no_))).normalized(),
            clear_outer=True,
        )
    bm.to_mesh(r.data)
    bm.free()
    print("RUG", [round(v, 2) for v in L_], flush=True)
    # what is kept behind and beside a chair, and what gets left at the door
    append("cardboard_box_01", (5.16, 0, 3.98), 0.12, 0.92, name="us_box")
    append("football", (5.20, 0, 3.30), 1.0, 0.95, name="us_ball", only="football_inflated")
    for o in [o for o in bpy.data.objects if o.name.startswith("lv_basket")]:
        o.matrix_world = Matrix.Translation(P(0, 0, -0.02)) @ o.matrix_world
    for o in [o for o in bpy.data.objects if o.name.split(".")[0] == "dr_mat"]:
        bpy.data.objects.remove(o)


def kilim(at, w, l, yaw):
    """A flat-woven wool rug: bands of hand-dyed yarn whose colour drifts from one shot to the next, edges that waver, a knotted fringe at both ends, 7 mm of body."""
    g = random.Random(21)
    M = Matrix.Translation(P(*at)) @ Matrix.Rotation(yaw, 4, "Z")
    nx, ny = 120, 180
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    V = []
    from mathutils import noise as mn

    for j in range(ny + 1):
        for i in range(nx + 1):
            u, v = i / nx, j / ny
            e = min(u, 1 - u) * w
            f = min(v, 1 - v) * l
            x = (u - 0.5) * w
            y = (v - 0.5) * l
            q = Vector((x * 2.1, y * 2.1, 3.0))
            x += (u - 0.5) * 2 * 0.012 * mn.noise(Vector((0, y * 3.1, 7.0)))
            y += (v - 0.5) * 2 * 0.010 * mn.noise(Vector((x * 3.3, 0, 5.0)))
            h = 0.0072 * min(1, e / 0.006, f / 0.006) ** 0.5 + max(
                0, 0.0035 * mn.noise(q) + 0.0022 * mn.noise(q * 2.7)
            )
            c = math.hypot(u * w - 0.05, v * l - 0.04)
            h += 0.016 * math.exp(-((c / 0.16) ** 2))  # one corner has lifted
            V.append(bm.verts.new(Vector((x, y, h))))
    for j in range(ny):
        for i in range(nx):
            f = bm.faces.new(
                (
                    V[j * (nx + 1) + i],
                    V[j * (nx + 1) + i + 1],
                    V[(j + 1) * (nx + 1) + i + 1],
                    V[(j + 1) * (nx + 1) + i],
                )
            )
            f.smooth = True
            for lp, (a, b) in zip(f.loops, ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))):
                lp[uv].uv = (a / nx * w, b / ny * l)
    me = bpy.data.meshes.new("us_kilim")
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new("us_kilim", me)
    bpy.data.collections["interior"].objects.link(o)
    o.matrix_world = M
    m = bpy.data.materials.new("kilim")
    m.use_nodes = True
    nt = m.node_tree
    N, L = nt.nodes, nt.links
    b = N["Principled BSDF"]
    b.inputs["Roughness"].default_value = 0.93
    b.inputs["Specular IOR Level"].default_value = 0.18
    b.inputs["Sheen Weight"].default_value = 0.25
    b.inputs["Sheen Roughness"].default_value = 0.5
    me.materials.append(m)
    t = N.new("ShaderNodeUVMap")
    xy = N.new("ShaderNodeSeparateXYZ")
    L.new(t.outputs[0], xy.inputs[0])
    nz = N.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 9.0
    nz.inputs["Detail"].default_value = 3
    L.new(t.outputs[0], nz.inputs["Vector"])  # the weaver's line is never dead straight
    y = val(nt, "ADD", xy.outputs[1], val(nt, "MULTIPLY", val(nt, "SUBTRACT", nz.outputs[0], 0.5), 0.016))
    r = N.new("ShaderNodeValToRGB")
    L.new(val(nt, "DIVIDE", y, l), r.inputs[0])
    r.color_ramp.interpolation = "CONSTANT"
    E, U, K, O = (
        (0.50, 0.43, 0.33, 1),
        (0.235, 0.082, 0.048, 1),
        (0.070, 0.066, 0.068, 1),
        (0.36, 0.235, 0.105, 1),
    )
    B_ = [
        (0, U),
        (0.035, E),
        (0.055, K),
        (0.066, E),
        (0.115, O),
        (0.127, E),
        (0.185, K),
        (0.200, U),
        (0.235, E),
        (0.246, U),
        (0.262, K),
        (0.275, E),
    ]
    half = B_ + [(0.40, O), (0.408, E), (0.452, K), (0.462, E)]
    st = half[:]
    cur = [(a, half[i + 1][0] if i + 1 < len(half) else 0.5, c) for i, (a, c) in enumerate(half)]
    st += [
        (1 - b_ + 0.004 * ((i * 7) % 3 - 1) if i else 1 - b_, c)
        for i, (a, b_, c) in reversed(list(enumerate(cur)))
        if b_ < 0.5
    ]
    st = sorted(st, key=lambda q: q[0])[:32]
    el = r.color_ramp.elements
    el[0].position, el[0].color = st[0]
    el[1].position, el[1].color = st[1]
    for a, c in st[2:]:
        k = el.new(a)
        k.color = c
    ab = N.new("ShaderNodeTexNoise")
    mp = N.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1.3, 95.0, 1.0)
    L.new(t.outputs[0], mp.inputs["Vector"])
    L.new(mp.outputs[0], ab.inputs["Vector"])
    ab.inputs["Scale"].default_value = 1.0
    ab.inputs["Detail"].default_value = 4
    wr = N.new("ShaderNodeTexNoise")
    wr.inputs["Scale"].default_value = 1.6
    wr.inputs["Detail"].default_value = 5
    L.new(t.outputs[0], wr.inputs["Vector"])  # walked paler where the chair is pushed back
    k = val(nt, "MULTIPLY", ramp(nt, ab.outputs[0], 0.25, 0.75), 0.46)
    k = val(nt, "ADD", k, val(nt, "MULTIPLY", ramp(nt, wr.outputs[0], 0.3, 0.7), 0.30))
    k = val(nt, "ADD", k, 0.60)
    cb = N.new("ShaderNodeCombineXYZ")
    [L.new(k, cb.inputs[i]) for i in range(3)]
    c = math_(nt, "MULTIPLY", r.outputs[0], cb.outputs[0])
    wf = val(nt, "SINE", val(nt, "MULTIPLY", xy.outputs[1], 2 * math.pi / 0.0034))
    wp = val(nt, "SINE", val(nt, "MULTIPLY", xy.outputs[0], 2 * math.pi / 0.0062))
    hh = val(nt, "MULTIPLY", wf, wp)
    hh = val(nt, "ADD", hh, val(nt, "MULTIPLY", ab.outputs[0], 1.6))
    bp = N.new("ShaderNodeBump")
    bp.inputs["Distance"].default_value = 0.0009
    bp.inputs["Strength"].default_value = 0.8
    L.new(hh, bp.inputs["Height"])
    L.new(bp.outputs[0], b.inputs["Normal"])
    dk = val(nt, "ADD", val(nt, "MULTIPLY", hh, 0.07), 0.93)
    cb2 = N.new("ShaderNodeCombineXYZ")
    [L.new(dk, cb2.inputs[i]) for i in range(3)]
    L.new(math_(nt, "MULTIPLY", c, cb2.outputs[0]), b.inputs["Base Color"])
    fm = bpy.data.materials.new("kilim_fringe")
    fm.use_nodes = True
    q = fm.node_tree.nodes["Principled BSDF"]
    q.inputs["Base Color"].default_value = (0.44, 0.385, 0.30, 1)
    q.inputs["Roughness"].default_value = 0.95
    cu = bpy.data.curves.new("us_fringe", "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth = 0.0013
    cu.bevel_resolution = 1
    cu.materials.append(fm)
    n = int(w / 0.0165)
    for sg in (-1, 1):
        for i in range(n):
            x = (i + 0.5) / n * w - w / 2
            lean = g.gauss(0, 0.012) + 0.014 * math.sin(i * 0.21 + sg)
            ln = g.uniform(0.055, 0.082)
            for s_ in range(4):
                a = [
                    (x + g.uniform(-0.004, 0.004), sg * (l / 2 - 0.003), 0.006),
                    (x + lean * 0.15, sg * (l / 2 + 0.012), 0.0055),
                ] + [
                    (
                        x + lean * f + (s_ - 1.5) * 0.0042 * f + g.gauss(0, 0.0016),
                        sg * (l / 2 + 0.012 + ln * f),
                        0.0018 + 0.0012 * g.random(),
                    )
                    for f in (0.35, 0.7, 1.0)
                ]
                sp = cu.splines.new("POLY")
                sp.points.add(4)
                [setattr(sp.points[z], "co", (*a[z], 1)) for z in range(5)]
    f = bpy.data.objects.new("us_fringe", cu)
    bpy.data.collections["interior"].objects.link(f)
    f.matrix_world = M


def nook():
    """The reading corner as somebody left it: chair, table and lamp within arm's reach on a woven rug, a picture nobody has hung yet, books in a pile."""
    from house import append

    bpy.context.view_layer.update()
    of = lambda *n: [o for o in bpy.data.objects if o.name.split(".")[0] in n]
    for o in of("us_mat", "us_ball", "us_box"):
        bpy.data.objects.remove(o)
    kilim((4.28, 0, 2.08), 1.75, 2.65, 0.07)

    def shift(d, *n):
        for o in of(*n):
            o.matrix_world = Matrix.Translation(P(*d)) @ o.matrix_world

    shift((-0.02, 0.007, 0.0), "us_chair")
    shift((-0.13, 0.007, -0.13), "us_side", "us_cup", "us_book")
    shift((0.02, 0, -0.36), "lv_basket")
    shift((0.03, 0, 0.22), "us_uke")
    before = set(bpy.data.objects)
    w, h = 0.70, 0.96
    e = 0.024  # a framed print standing on the floor, tipped against the wall
    for a, c in (
        ((-0.030, 0, -w / 2), (0, e, w / 2)),
        ((-0.030, h - e, -w / 2), (0, h, w / 2)),
        ((-0.030, e, -w / 2), (0, h - e, -w / 2 + e)),
        ((-0.030, e, w / 2 - e), (0, h - e, w / 2)),
    ):
        box("us_frame", a, c, "oak_cab", bev=0.0015)
    box("us_frback", (-0.006, e, -w / 2 + e), (-0.002, h - e, w / 2 - e), "paper", bev=0)
    grid(
        "us_print",
        2,
        2,
        lambda u, v: (-0.0195, h - 0.15 - v * (h - 0.32), -w / 2 + 0.105 + u * (w - 0.21)),
        lambda u, v: (0.12 + 0.76 * u, 1 - v),
        "art",
        "interior",
    )
    box("us_frmat", (-0.0185, e, -w / 2 + e), (-0.012, h - e, w / 2 - e), "paper", bev=0)
    K = (
        Matrix.Translation(P(5.335, 0.001, 3.44))
        @ Matrix.Rotation(-0.035, 4, "Z")
        @ Matrix.Rotation(math.asin(0.128 / h), 4, "Y")
    )
    bpy.context.view_layer.update()
    for o in set(bpy.data.objects) - before:
        o.matrix_world = K @ o.matrix_world
    y = 0.0
    for i, (k, dx, dz, a, t) in enumerate(
        (
            ("catalogue_hardcover_01_cover55", 0, 0, 14, 0.024),
            ("catalogue_hardcover_01_cover44", 0.012, -0.010, 9, 0.018),
            ("catalogue_hardcover_01_cover60", -0.014, 0.018, 23, 0.034),
            ("book_softcover_01_cover67", 0.02, 0.01, -6, 0.040),
            ("magazine_01_cover50", -0.01, -0.02, 37, 0.008),
        )
    ):
        append("decorative_book_set_01", (0, 0, 0), 0, 1.0, only=k, name=f"us_pile{i}")
        turn(f"us_pile{i}", (0, 90, a + 80), (5.02 + dx, y, 3.28 + dz))
        y += t + 0.0006


def track():
    """What the sheers hang from: a slim aluminium rail on short posts, gliders at every fold, hooks into a sewn heading, end caps; the cloth sags a little between hooks."""
    y = 2.669
    bpy.context.view_layer.update()
    for o in [o for o in bpy.data.objects if o.name.split(".")[0] in ("trk", "track")]:
        bpy.data.objects.remove(o)
    for a, c in (
        ((-3.90, y + 0.021, 0.1085), (3.90, y + 0.034, 0.1315)),
        ((-3.904, y + 0.018, 0.106), (-3.896, y + 0.037, 0.134)),
        ((3.896, y + 0.018, 0.106), (3.904, y + 0.037, 0.134)),
    ):
        box("trk", a, c, "plastic_white", bev=0.0012)
    for x in (-3.7, -2.6, -1.3, 0, 1.3, 2.6, 3.7):
        box("trk_post", (x - 0.005, y + 0.034, 0.115), (x + 0.005, 2.96, 0.125), "plastic_white", bev=0.001)
    for n_ in ("sheer_l", "sheer_r"):
        o = next(q for q in bpy.data.objects if q.name.split(".")[0] == n_)
        w = [(v, o.matrix_world @ v.co) for v in o.data.vertices]
        top = sorted([(q.x, -q.y) for v, q in w if q.z > y - 0.004])
        xs = np.array([t[0] for t in top])
        zs = np.array([t[1] for t in top])
        lo, hi = xs.min(), xs.max()
        k = max(6, round((hi - lo) / 0.075))
        X = (
            np.linspace(lo + 0.012, hi - 0.012, k)
            + np.r_[0, np.random.default_rng(4).normal(0, 0.006, k - 2), 0]
        )
        for x in X:
            z = float(zs[np.argmin(abs(xs - x))])
            box(
                "trk_glide",
                (x - 0.006, y + 0.010, 0.113),
                (x + 0.006, y + 0.022, 0.127),
                "plastic_white",
                bev=0.001,
            )
            tube(
                "trk_hook",
                [
                    (x, y + 0.012, 0.120),
                    (x, y + 0.004, 0.120 * 0.5 + z * 0.5),
                    (x, y - 0.012, z + 0.002),
                    (x, y - 0.034, z + 0.0025),
                ],
                0.0011,
                "brushed",
                n=8,
            )
        for v, q in w:
            if q.z > y - 0.30:
                d = np.abs(X - q.x).min()
                sag = 0.0085 * min(1, d / 0.036) ** 1.6 * max(0, 1 - (y - q.z) / 0.30)
                v.co = o.matrix_world.inverted() @ Vector((q.x, q.y, q.z - sag))
        print("TRACK", n_, k, "hooks", flush=True)


def settle():
    """What two critics still saw in the reading corner: a pot without soil, a book leaning on air, a print without glass, a shade without a seam, a wall nobody has touched."""
    from house import append
    import random
    from mathutils import noise as mn

    rr = random.Random(12)
    bpy.context.view_layer.update()
    of = lambda *n: [o for o in bpy.data.objects if o.name.split(".")[0] in n]
    # potting soil a hand's breadth below the rim, heaped a little round the stems, with bark chips and a few dropped leaves
    px, pz = 4.98, 0.62
    n = 72
    R_ = 22
    V = []
    for j in range(R_ + 1):
        for i in range(n):
            a = 6.2832 * i / n
            q = 0.2065 * j / R_
            x, z = px + q * math.cos(a), pz + q * math.sin(a)
            V.append(
                tuple(
                    P(
                        x,
                        0.362
                        + 0.012 * math.exp(-((q / 0.07) ** 2))
                        + 0.006 * mn.noise((x * 22, z * 22, 1.0))
                        + 0.0035 * mn.noise((x * 70, z * 70, 3.0))
                        - 0.004 * (j == R_),
                        z,
                    )
                )
            )
    F_ = [
        (j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i)
        for j in range(R_)
        for i in range(n)
    ]
    me = bpy.data.meshes.new("us_soil")
    me.from_pydata(V, [], F_)
    o = bpy.data.objects.new("us_soil", me)
    bpy.data.collections["interior"].objects.link(o)
    m = bpy.data.materials.new("us_soil")
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    k = nt.nodes.new("ShaderNodeValToRGB")
    k.color_ramp.elements[0].position = 0.32
    k.color_ramp.elements[0].color = (0.012, 0.008, 0.005, 1)
    k.color_ramp.elements[1].position = 0.72
    k.color_ramp.elements[1].color = (0.075, 0.048, 0.030, 1)
    nt.links.new(speck(nt, 90.0, 8.0), k.inputs[0])
    nt.links.new(k.outputs[0], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.95
    bp = nt.nodes.new("ShaderNodeBump")
    bp.inputs["Distance"].default_value = 0.004
    nt.links.new(speck(nt, 160.0, 6.0), bp.inputs["Height"])
    nt.links.new(bp.outputs[0], b.inputs["Normal"])
    me.materials.append(m)
    [f.__setattr__("use_smooth", True) for f in me.polygons]
    # each row's last book tips the other way and comes to rest against its neighbours; the others stand a little in or out
    parts = of("dr_book", "dr_book_pages", "dr_book_title")
    info = []
    for o in parts:
        w = [o.matrix_world @ v.co for v in o.data.vertices]
        info.append(
            (
                o,
                min(-v.y for v in w),
                max(-v.y for v in w),
                min(v.z for v in w),
                max(v.z for v in w),
                min(v.x for v in w),
            )
        )
    for y in (1.16, 1.56):
        row = [q for q in info if y - 0.004 < q[3] and q[4] < y + 0.36 and q[5] > 5.2]
        body = sorted([q for q in row if q[0].name.split(".")[0] == "dr_book"], key=lambda q: q[1])
        last = body[-1]
        up = max(q[2] for q in body[:-1])
        base = min(
            -(o_ := last[0].matrix_world @ v.co).y
            for v in last[0].data.vertices
            if (last[0].matrix_world @ v.co).z < y + 0.012
        )
        tilt = 0.20
        K = (
            Matrix.Translation(P(0, y, base))
            @ Matrix.Rotation(-2 * tilt, 4, "X")
            @ Matrix.Translation(-P(0, y, base))
        )
        mv = [q for q in row if (q[1] + q[2]) / 2 > up + 0.004]
        top = lambda M: min(-(M @ (q[0].matrix_world @ v.co)).y for q in mv for v in q[0].data.vertices)
        if top(K) > top(Matrix()) + 1e-4:
            K = (
                Matrix.Translation(P(0, y, base))
                @ Matrix.Rotation(2 * tilt, 4, "X")
                @ Matrix.Translation(-P(0, y, base))
            )
        t_ = top(K)
        K = Matrix.Translation(P(0, 0, up + 0.0006 - t_)) @ K
        low = min((K @ (q[0].matrix_world @ v.co)).z for q in mv for v in q[0].data.vertices)
        K = Matrix.Translation(P(0, y + 0.0004 - low, 0)) @ K
        print(
            "BOOK",
            y,
            "row end",
            round(up, 3),
            "was",
            round(base, 3),
            "touches from",
            round(t_, 3),
            flush=True,
        )
        for q in mv:
            q[0].matrix_world = K @ q[0].matrix_world
        for bq in body[:-1]:
            d = rr.uniform(-0.004, 0.012) if rr.random() < 0.7 else rr.uniform(0.012, 0.024)
            for q in row:
                if q not in mv and bq[1] - 0.0006 <= (q[1] + q[2]) / 2 <= bq[2] + 0.0006:
                    q[0].matrix_world = Matrix.Translation((d, 0, 0)) @ q[0].matrix_world
    y = 1.1605
    for i, (k, a, t) in enumerate(
        (("catalogue_hardcover_01_cover44", 4, 0.018), ("book_softcover_01_cover67", -9, 0.040))
    ):
        append("decorative_book_set_01", (0, 0, 0), 0, 1.0, only=k, name=f"us_flat{i}")
        o = turn(f"us_flat{i}", (0, 90, a + 90), (5.385, y, 2.93))
        e = np.array([v.co[:] for v in o.data.vertices])
        print("FLAT", k, (e.max(0) - e.min(0)).round(3), flush=True)
        y += float(e[:, 2].max() - e[:, 2].min()) + 0.0004
    fr = [o for o in of("dr_frame") if (o.matrix_world @ Vector(o.bound_box[0])).x > 5.0]
    [
        o.__setattr__("matrix_world", Matrix.Translation(P(0, 0, 0.12)) @ o.matrix_world)
        for o in fr
        if not o.parent
    ]
    # glass over the leaning print: the same sheet, now with a polished coat that mirrors the window
    for n_ in ("us_print", "us_frmat"):
        for o in of(n_):
            m = o.data.materials[0].copy()
            m.name = n_ + "_glazed"
            o.data.materials[0] = m
            b = next(q for q in m.node_tree.nodes if q.type == "BSDF_PRINCIPLED")
            b.inputs["Coat Weight"].default_value = 1.0
            b.inputs["Coat Roughness"].default_value = 0.015
            b.inputs["Coat IOR"].default_value = 1.52
    # the lamp: woven shade that lets some light through, rolled trims, a seam, a joint and a switch on the pole
    x, z = 4.92, 1.52
    m = bpy.data.materials["lamp_shade"]
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    g = nt.nodes.new("ShaderNodeNewGeometry")
    sp = math_(nt, "MULTIPLY", g.outputs["Position"], (1.0, 1.0, 0.25))
    sl = math_(nt, "MULTIPLY", g.outputs["Position"], (0.25, 0.25, 1.0))
    wv = val(nt, "ADD", speck(nt, 900.0, 2.0, sp), speck(nt, 900.0, 2.0, sl))
    mx = nt.nodes.new("ShaderNodeMix")
    mx.data_type = "RGBA"
    mx.inputs[6].default_value = (0.43, 0.385, 0.31, 1)
    mx.inputs[7].default_value = (0.64, 0.59, 0.50, 1)
    nt.links.new(ramp(nt, wv, 0.8, 1.2), mx.inputs[0])
    nt.links.new(mx.outputs[2], b.inputs["Base Color"])
    bp = nt.nodes.new("ShaderNodeBump")
    bp.inputs["Distance"].default_value = 0.0006
    nt.links.new(wv, bp.inputs["Height"])
    nt.links.new(bp.outputs[0], b.inputs["Normal"])
    tr = nt.nodes.new("ShaderNodeBsdfTranslucent")
    nt.links.new(mx.outputs[2], tr.inputs[0])
    ms = nt.nodes.new("ShaderNodeMixShader")
    ms.inputs[0].default_value = 0.38
    out = next(q for q in nt.nodes if q.type == "OUTPUT_MATERIAL")
    nt.links.new(b.outputs[0], ms.inputs[1])
    nt.links.new(tr.outputs[0], ms.inputs[2])
    nt.links.new(ms.outputs[0], out.inputs["Surface"])
    before = set(bpy.data.objects)
    for r_, h_ in ((0.1152, 1.5575), (0.1652, 1.2925)):
        tube(
            "us_ltrim",
            [(x + r_ * math.cos(a), h_, z + r_ * math.sin(a)) for a in [6.2832 * i / 60 for i in range(61)]],
            0.0030,
            "linen_grey",
            n=10,
        )
    a = 3.9
    tube(
        "us_lseam",
        [
            (x + (0.1158 + 0.05 * u) * math.cos(a), 1.557 - 0.264 * u, z + (0.1158 + 0.05 * u) * math.sin(a))
            for u in (0, 0.33, 0.66, 1)
        ],
        0.0012,
        "linen_grey",
        n=8,
    )
    T_ = (
        Matrix.Translation(P(x, 1.42, z))
        @ Matrix.Rotation(0.026, 4, "X")
        @ Matrix.Rotation(-0.015, 4, "Y")
        @ Matrix.Translation(-P(x, 1.42, z))
    )
    bpy.context.view_layer.update()
    for o in [q for q in bpy.data.objects if q not in before] + of("us_lshade"):
        o.matrix_world = T_ @ o.matrix_world
    lathe(
        "us_ljoint",
        [(0, 0.735), (0.0098, 0.735), (0.0105, 0.738), (0.0105, 0.757), (0.0098, 0.760), (0, 0.760)],
        (x, 0, z),
        "brushed",
        n=32,
    )
    lathe(
        "us_lswitch",
        [(0, 1.17), (0.0125, 1.17), (0.0135, 1.174), (0.0135, 1.205), (0.0120, 1.210), (0, 1.210)],
        (x, 0, z),
        "steel_black",
        n=32,
    )
    # the wall has been lived with: fine roller stipple, two filled holes
    nt, N, L, b, mix = nodes("plaster")
    g = N.new("ShaderNodeNewGeometry").outputs["Position"]
    f = b.inputs["Base Color"].links[0].from_socket

    def spot(at, r, sq=(1, 1, 1), soft=0.5):
        q = N.new("ShaderNodeVectorMath")
        q.operation = "LENGTH"
        L.new(math_(nt, "MULTIPLY", math_(nt, "SUBTRACT", g, tuple(P(*at))), sq), q.inputs[0])
        return val(
            nt,
            "SUBTRACT",
            1.0,
            ramp(
                nt,
                val(
                    nt,
                    "ADD",
                    q.outputs["Value"],
                    val(nt, "MULTIPLY", val(nt, "SUBTRACT", speck(nt, 38.0, 4.0), 0.5), r * 0.9),
                ),
                r * (1 - soft),
                r,
            ),
        )

    f = tint(nt, f, val(nt, "MULTIPLY", spot((5.5, 1.93, 2.28), 0.022), 0.32), (1.0, 1.0, 1.0), "MIX")
    f = tint(nt, f, val(nt, "MULTIPLY", spot((5.5, 1.71, 3.02), 0.012), 0.6), (1.0, 1.0, 1.0), "MIX")
    L.new(f, b.inputs["Base Color"])
    bp = N.new("ShaderNodeBump")
    bp.inputs["Distance"].default_value = 0.00045
    bp.inputs["Strength"].default_value = 0.6
    L.new(speck(nt, 210.0, 3.0), bp.inputs["Height"])
    if b.inputs["Normal"].links:
        L.new(b.inputs["Normal"].links[0].from_socket, bp.inputs["Normal"])
    L.new(bp.outputs[0], b.inputs["Normal"])


def tint(nt, c, fac, col, mode="MULTIPLY"):
    x = nt.nodes.new("ShaderNodeMix")
    x.data_type = "RGBA"
    x.blend_type = mode
    x.inputs[7].default_value = (*col, 1)
    nt.links.new(fac, x.inputs[0])
    nt.links.new(c, x.inputs[6])
    return x.outputs[2]


def ramp(nt, v, lo, hi):
    r = nt.nodes.new("ShaderNodeMapRange")
    r.interpolation_type = "SMOOTHSTEP"
    r.inputs[1].default_value = lo
    r.inputs[2].default_value = hi
    nt.links.new(v, r.inputs[0])
    return r.outputs[0]


def aged():
    """Outdoor timber silvers and limestone darkens from its joints inward: moss and soil creep in along the edges, rain leaves grey tide marks, lichen sits in small pale and black rosettes."""
    m = bpy.data.materials["oak_cab"].copy()
    m.name = "slat_old"
    nt = m.node_tree
    L = nt.links
    b = next(x for x in nt.nodes if x.type == "BSDF_PRINCIPLED")
    s = b.inputs["Base Color"]
    c = s.links[0].from_socket
    h = nt.nodes.new("ShaderNodeHueSaturation")
    h.inputs["Saturation"].default_value = 0.55
    h.inputs["Value"].default_value = 0.80
    L.new(c, h.inputs["Color"])
    g = nt.nodes.new("ShaderNodeNewGeometry").outputs["Position"]
    r = nt.nodes.new("ShaderNodeObjectInfo").outputs["Random"]
    x = nt.nodes.new("ShaderNodeMix")
    x.data_type = "RGBA"
    L.new(
        val(
            nt,
            "MINIMUM",
            val(
                nt,
                "ADD",
                0.50,
                val(
                    nt,
                    "ADD",
                    val(nt, "MULTIPLY", r, 0.28),
                    val(
                        nt,
                        "MULTIPLY",
                        ramp(nt, speck(nt, 1.3, 5.0, math_(nt, "MULTIPLY", g, (1.0, 6.0, 6.0))), 0.4, 0.65),
                        0.22,
                    ),
                ),
            ),
            1.0,
        ),
        x.inputs[0],
    )
    L.new(c, x.inputs[6])
    L.new(h.outputs[0], x.inputs[7])
    c = x.outputs[2]
    c = tint(
        nt,
        c,
        val(
            nt,
            "MULTIPLY",
            ramp(nt, speck(nt, 1.0, 6.0, math_(nt, "MULTIPLY", g, (2.2, 90.0, 90.0))), 0.52, 0.70),
            0.55,
        ),
        (0.42, 0.38, 0.33),
    )
    L.new(c, s)
    for l in list(b.inputs["Roughness"].links):
        L.remove(l)
    b.inputs["Roughness"].default_value = 0.86
    b.inputs["Specular IOR Level"].default_value = 0.25
    n = 0
    for o in bpy.data.objects:
        if o.name.split(".")[0] == "slat" and o.users_collection and o.users_collection[0].name == "exterior":
            for i, k in enumerate(o.data.materials):
                if k and k.name == "oak_cab":
                    o.data.materials[i] = m
                    n += 1
    m = bpy.data.materials["paving"]
    nt = m.node_tree
    L = nt.links
    b = next(x for x in nt.nodes if x.type == "BSDF_PRINCIPLED")
    s = b.inputs["Base Color"]
    c = s.links[0].from_socket
    q = nt.nodes.new("ShaderNodeNewGeometry").outputs["Position"]
    e = nt.nodes.new("ShaderNodeSeparateXYZ")
    L.new(q, e.inputs[0])
    w = []
    for k in ("px0", "px1", "py0", "py1"):
        a = nt.nodes.new("ShaderNodeAttribute")
        a.attribute_type = "OBJECT"
        a.attribute_name = k
        w.append(a.outputs["Fac"])
    d = val(
        nt,
        "MINIMUM",
        val(nt, "MINIMUM", val(nt, "SUBTRACT", e.outputs[0], w[0]), val(nt, "SUBTRACT", w[1], e.outputs[0])),
        val(nt, "MINIMUM", val(nt, "SUBTRACT", e.outputs[1], w[2]), val(nt, "SUBTRACT", w[3], e.outputs[1])),
    )
    grit = val(
        nt,
        "ADD",
        val(nt, "MULTIPLY", speck(nt, 9.0, 8.0), 0.10),
        val(nt, "MULTIPLY", speck(nt, 70.0, 4.0), 0.05),
    )
    some = ramp(nt, speck(nt, 1.5, 3.0), 0.45, 0.62)
    creep = val(
        nt,
        "MULTIPLY",
        ramp(nt, val(nt, "SUBTRACT", grit, d), 0.020, 0.052),
        val(nt, "ADD", 0.12, val(nt, "MULTIPLY", some, 0.88)),
    )
    film = ramp(nt, speck(nt, 0.55, 6.0), 0.46, 0.66)
    dots = ramp(nt, speck(nt, 62.0, 3.0), 0.66, 0.70)
    pale = ramp(nt, speck(nt, 47.0, 3.0), 0.69, 0.72)
    c = tint(nt, c, val(nt, "MULTIPLY", creep, 0.60), (0.47, 0.44, 0.36))
    c = tint(nt, c, val(nt, "MULTIPLY", film, 0.45), (0.66, 0.64, 0.58))
    c = tint(nt, c, val(nt, "MULTIPLY", dots, 0.55), (0.36, 0.34, 0.29))
    c = tint(nt, c, val(nt, "MULTIPLY", val(nt, "MULTIPLY", pale, film), 0.35), (0.50, 0.49, 0.42), "MIX")
    L.new(c, s)
    k_ = 0
    for o in bpy.data.objects:
        if o.name.split(".")[0] == "paver":
            v = [o.matrix_world @ Vector(p) for p in o.bound_box]
            o["px0"] = min(p.x for p in v)
            o["px1"] = max(p.x for p in v)
            o["py0"] = min(p.y for p in v)
            o["py1"] = max(p.y for p in v)
            k_ += 1
    for o in bpy.data.objects:
        if o.name.startswith("outdoor_set") and o.type == "MESH":
            for k in o.data.materials:
                if k and k.use_nodes and not k.get("aged"):
                    t = k.node_tree
                    b = next((x for x in t.nodes if x.type == "BSDF_PRINCIPLED"), None)
                    if b and b.inputs["Base Color"].links:
                        h = t.nodes.new("ShaderNodeHueSaturation")
                        h.inputs["Saturation"].default_value = 0.52
                        h.inputs["Value"].default_value = 0.86
                        t.links.new(b.inputs["Base Color"].links[0].from_socket, h.inputs["Color"])
                        t.links.new(h.outputs[0], b.inputs["Base Color"])
                        k["aged"] = 1
    print("AGED slats", n, "pavers", k_, flush=True)


def lamp():
    """A reading lamp behind the chair, its cord run along the skirting to the power point."""
    x, z = 4.92, 1.52
    m = bpy.data.materials.new("lamp_shade")
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.55, 0.50, 0.42, 1)
    b.inputs["Roughness"].default_value = 0.9
    b.inputs["Transmission Weight"].default_value = 0
    lathe(
        "us_lbase",
        [(0, 0), (0.135, 0), (0.140, 0.004), (0.138, 0.014), (0.020, 0.020), (0.012, 0.030), (0, 0.030)],
        (x, 0, z),
        "steel_black",
        n=72,
    )
    tube("us_lpole", [(x, 0.02, z), (x, 0.70, z), (x, 1.30, z), (x, 1.36, z)], 0.0075, "steel_black", n=20)
    o = lathe(
        "us_lshade",
        [(0.115, 1.56), (0.165, 1.29), (0.1635, 1.29), (0.1135, 1.56)],
        (x, 0, z),
        "linen_grey",
        n=72,
    )
    [q.data.materials.__setitem__(0, m) for q in bpy.data.objects if q.name.startswith("us_lshade")]
    tube(
        "us_lcord",
        bez(
            [
                (x + 0.13, 0.012, z - 0.02),
                (x + 0.22, 0.004, z - 0.06),
                (x + 0.36, 0.0035, z + 0.02),
                (x + 0.45, 0.0035, z - 0.16),
                (5.47, 0.06, 1.20),
                (5.488, 0.275, 1.17),
            ],
            12,
        ),
        0.0026,
        "rubber",
        n=8,
    )


def cirrus(nt=None):
    """Thin high cloud over a sea-breeze afternoon. Seen by the eye and in the glass only: too thin to change the light, so the light stays that of a clear sky."""
    nt = nt or bpy.context.scene.world.node_tree
    N = nt.nodes
    L = nt.links
    bg = next(n for n in N if n.type == "BACKGROUND")
    if not bg.inputs[0].links:
        return
    sky = bg.inputs[0].links[0].from_socket
    d = N.new("ShaderNodeTexCoord").outputs["Generated"]
    s = N.new("ShaderNodeSeparateXYZ")
    L.new(d, s.inputs[0])
    z = val(nt, "MAXIMUM", s.outputs[2], 0.02)
    c = N.new("ShaderNodeCombineXYZ")
    h = val(nt, "ADD", z, 0.12)
    L.new(val(nt, "DIVIDE", s.outputs[0], h), c.inputs[0])
    L.new(
        val(nt, "DIVIDE", s.outputs[1], h), c.inputs[1]
    )  # a flat layer far overhead, so streaks close up toward the horizon
    r = N.new("ShaderNodeVectorRotate")
    r.rotation_type = "Z_AXIS"
    r.inputs["Angle"].default_value = 0.62
    L.new(c.outputs[0], r.inputs[0])
    q = r.outputs[0]
    w = N.new("ShaderNodeTexNoise")
    w.inputs["Scale"].default_value = 0.9
    w.inputs["Detail"].default_value = 3
    L.new(q, w.inputs["Vector"])
    q = math_(
        nt,
        "ADD",
        q,
        math_(nt, "MULTIPLY", math_(nt, "SUBTRACT", w.outputs[1], (0.5, 0.5, 0.5)), (0.9, 0.9, 0.0)),
    )
    streak = speck(nt, 1.5, 9.0, math_(nt, "MULTIPLY", q, (0.42, 2.1, 1.0)))
    field = speck(nt, 0.55, 2.0, q)
    fib = speck(nt, 1.5, 10.0, math_(nt, "MULTIPLY", q, (1.3, 13.0, 1.0)))
    streak = val(nt, "ADD", streak, val(nt, "MULTIPLY", val(nt, "SUBTRACT", fib, 0.5), 0.30))
    a = val(nt, "MULTIPLY", val(nt, "MAXIMUM", val(nt, "SUBTRACT", streak, 0.42), 0.0), 3.4)
    b = val(
        nt,
        "MINIMUM",
        val(nt, "MAXIMUM", val(nt, "MULTIPLY", val(nt, "SUBTRACT", field, 0.44), 4.5), 0.0),
        1.0,
    )
    f = val(nt, "MINIMUM", val(nt, "MULTIPLY", val(nt, "MULTIPLY", a, b), 0.8), 0.52)
    lp = N.new("ShaderNodeLightPath")
    f = val(
        nt,
        "MULTIPLY",
        f,
        val(
            nt,
            "MAXIMUM",
            lp.outputs["Is Camera Ray"],
            val(nt, "MAXIMUM", lp.outputs["Is Transmission Ray"], lp.outputs["Is Singular Ray"]),
        ),
    )
    lum = N.new("ShaderNodeRGBToBW")
    L.new(sky, lum.inputs[0])
    k = N.new("ShaderNodeCombineColor")
    [
        L.new(val(nt, "MULTIPLY", val(nt, "ADD", lum.outputs[0], 0.02), v), k.inputs[i])
        for i, v in enumerate((2.6, 2.45, 2.3))
    ]
    x = N.new("ShaderNodeMix")
    x.data_type = "RGBA"
    L.new(f, x.inputs[0])
    L.new(sky, x.inputs[6])
    L.new(k.outputs[0], x.inputs[7])
    L.new(x.outputs[2], bg.inputs[0])


def lawnlife(tiles=None):
    """Grass that has been walked on, missed by the mower and dried by a week of sea wind: height that drifts over the lawn, straw among the
    green, blades laid over in patches. Tiles are half a metre wide, so height may only drift slowly, and each tile leans with the ground, or their edges show.
    """
    from mathutils import noise
    from garden import lawnH

    H_ = lambda x, z, f, k: noise.noise((x * f + k, z * f - k, k * 1.7))
    for o in tiles if tiles is not None else bpy.data.collections["turf_inst"].objects:
        w = o.matrix_world
        x, z = w.translation.x, -w.translation.y
        h = 1 + 0.34 * H_(x, z, 0.36, 3.0)
        lay = 0.10 * max(0.0, H_(x, z, 0.9, 21.0) - 0.12)
        a = 2.4 + 0.8 * H_(x, z, 0.3, 5.0)
        o.matrix_world = (
            Matrix.Translation(w.translation)
            @ Matrix(
                (
                    (1, 0, lay * math.cos(a), 0),
                    (0, 1, lay * math.sin(a), 0),
                    (
                        (lawnH(x + 0.2, z) - lawnH(x - 0.2, z)) / 0.4,
                        -(lawnH(x, z + 0.2) - lawnH(x, z - 0.2)) / 0.4,
                        h,
                        0,
                    ),
                    (0, 0, 0, 1),
                )
            )
            @ Matrix.Translation(-w.translation)
            @ w
        )
    nt = bpy.data.materials["grass"].node_tree
    N = nt.nodes
    L = nt.links
    g = N.new("ShaderNodeNewGeometry")
    i = g.outputs["Random Per Island"]
    dry = val(nt, "MULTIPLY", val(nt, "MAXIMUM", val(nt, "SUBTRACT", speck(nt, 1.3, 4.0), 0.46), 0.0), 1.3)
    f = val(nt, "LESS_THAN", i, val(nt, "ADD", 0.03, dry))
    tone = val(
        nt, "ADD", 0.70, val(nt, "MULTIPLY", val(nt, "FRACT", val(nt, "MULTIPLY", i, 37.0)), 0.62)
    )  # from a few blades in a hundred to about one in four are straw; every blade has its own depth of colour
    for m in [n for n in N if n.type == "MIX"]:
        l = m.inputs[7].links
        if not l or m.data_type != "RGBA" or m.label == "life":
            continue
        c = l[0].from_socket
        v = N.new("ShaderNodeVectorMath")
        v.operation = "SCALE"
        L.new(c, v.inputs[0])
        L.new(tone, v.inputs["Scale"])
        x = N.new("ShaderNodeMix")
        x.data_type = "RGBA"
        x.label = "life"
        L.new(val(nt, "MULTIPLY", f, 0.8), x.inputs[0])
        L.new(v.outputs[0], x.inputs[6])
        x.inputs[7].default_value = (0.205, 0.170, 0.095, 1)
        L.new(x.outputs[2], m.inputs[7])
        return


def panes():
    return [o for o in bpy.data.objects if o.name.split(".")[0] in ("glass_fixed", "glass_slide")]


def twopass(shoot):
    """Window glass drawn as two clean pictures and added: what is seen through it, then what it mirrors. Sampling both at once leaves the
    denoiser to guess at the mix, which smears reflected trees. The mirror is double glazing: two sheets, a hair out of parallel, very slightly wavy.
    """
    P_ = panes()
    M = bpy.data.materials
    old = [[k for k in o.data.materials] for o in P_]
    if "glass_see" not in M:
        m = M["glass"].copy()
        m.name = "glass_see"
        nt = m.node_tree
        N = nt.nodes
        mix = next(
            n
            for n in N
            if n.type == "MIX_SHADER" and any(l.from_node.type == "BSDF_GLOSSY" for l in n.inputs[2].links)
        )
        nt.links.remove(mix.inputs[2].links[0])
        d = N.new("ShaderNodeBsdfTransparent")
        d.inputs[0].default_value = (0, 0, 0, 1)
        nt.links.new(d.outputs[0], mix.inputs[2])
        m = M.new("glass_mir")
        m.use_nodes = True
        nt = m.node_tree
        N = nt.nodes
        L = nt.links
        N.clear()
        out = N.new("ShaderNodeOutputMaterial")
        fr = N.new("ShaderNodeFresnel")
        fr.inputs[0].default_value = 1.5
        g = N.new("ShaderNodeNewGeometry")
        ad = N.new("ShaderNodeAddShader")
        for i, (k, t, a) in enumerate(((1.9, (0, 0, 0), 0.00035), (1.6, (0.0016, 0, 0.0022), 0.0005))):
            n = math_(
                nt,
                "NORMALIZE",
                math_(
                    nt,
                    "ADD",
                    math_(
                        nt,
                        "ADD",
                        g.outputs["Normal"],
                        math_(
                            nt,
                            "MULTIPLY",
                            math_(nt, "SUBTRACT", noise3(nt, 1.1 + 0.6 * i), (0.5, 0.5, 0.5)),
                            (a * 14, a * 14, a * 14),
                        ),
                    ),
                    t,
                ),
                (0, 0, 0),
            )
            b = N.new("ShaderNodeBsdfGlossy")
            b.inputs["Roughness"].default_value = 0
            L.new(n, b.inputs["Normal"])
            c = N.new("ShaderNodeCombineColor")
            v = val(nt, "MULTIPLY", fr.outputs[0], k)
            [L.new(v, c.inputs[j]) for j in range(3)]
            L.new(c.outputs[0], b.inputs["Color"])
            L.new(b.outputs[0], ad.inputs[i])
        L.new(ad.outputs[0], out.inputs[0])

    def wear(n):
        for o in P_:
            for i in range(len(o.data.materials)):
                o.data.materials[i] = M[n]

    wear("glass_see")
    a = shoot()
    wear("glass_mir")
    s = bpy.context.scene
    ft = s.render.film_transparent
    s.render.film_transparent = True
    H = [
        o
        for o in bpy.data.objects
        if o not in P_ and o.type in ("MESH", "CURVE", "FONT", "EMPTY") and not o.is_holdout
    ]
    for o in H:
        o.is_holdout = True
    b = shoot()
    for o in H:
        o.is_holdout = False
    s.render.film_transparent = ft
    for o, k in zip(P_, old):
        for i, m in enumerate(k):
            o.data.materials[i] = m
    return a + np.nan_to_num(b)


def improve():
    if os.environ.get("DOOR"):
        dooropen(float(os.environ["DOOR"]))
    for c in bpy.data.collections:
        COL[c.name] = c
    if not os.path.exists(T + "slab_a.png"):
        sys.exit("run scanmix.py first")
    oak("oak_floor", (0.476, 0.326, 0.223), (0.275, 0.156, 0.074), 4.2, 2.2, 0.62)
    oak("oak_cab", (0.327, 0.227, 0.159), (0.345, 0.250, 0.170), 1.0, 1.5)
    trees()
    farleaf()
    strip()
    border()
    understory()
    neighbours()
    shrubs()
    details()
    handle()
    walls()
    plant()
    curtains()
    glassdust()
    (olivescan() if SCAN else (canopy(), scanbark()))
    rootsoil()
    lived()
    garden()
    lawnlife()
    scanfloor()
    props()
    paving()
    used()
    marks()
    towel()
    sink()
    (None if SCAN else (whips(), leaves(), silver()))
    weather()
    scans()
    steelwork()
    oven()
    tidy()
    wear()
    prints()
    wet()
    mend()
    nook()
    settle()
    track()
    aged()
    oak("walnut", (0.146, 0.071, 0.030), (0.135, 0.068, 0.032), 0.55, 1.0)
    table()
    (cirrus() if os.environ.get("CLOUD") else None)
    nt, N, L, b, mix = nodes("rug")
    L.new(
        math_(nt, "MULTIPLY", b.inputs["Base Color"].links[0].from_socket, (0.66, 0.63, 0.58)),
        b.inputs["Base Color"],
    )


if __name__ == "__main__" and sys.argv[1] == "stone":
    import time

    t = time.time()
    stone()
    print("stone", round(time.time() - t))
