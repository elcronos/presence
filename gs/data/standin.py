"""Small sunlit doorway used until pipeline/env delivers env.blend. Same frame and door position as the SPEC, simplified."""

import bpy, math, random, os, sys

sys.path.insert(0, os.path.dirname(__file__))
import sun
from mathutils import Vector


def B(x, y, z):
    return (x, -z, y)  # runtime -> Blender


def mat(name, col, rough=0.5, noise=None, scale=(1, 1, 1), bump=0.0, trans=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = nt.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*col, 1)
    b.inputs["Roughness"].default_value = rough
    if trans:
        b.inputs["Transmission Weight"].default_value = 0
        b.inputs["Subsurface Weight"].default_value = 0
    if noise:
        tc = nt.nodes.new("ShaderNodeTexCoord")
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = scale
        n = nt.nodes.new("ShaderNodeTexNoise")
        n.inputs["Scale"].default_value = 1
        n.inputs["Detail"].default_value = 6
        r = nt.nodes.new("ShaderNodeValToRGB")
        r.color_ramp.elements[0].color = (*col, 1)
        r.color_ramp.elements[1].color = (*noise, 1)
        r.color_ramp.elements[0].position = 0.32
        r.color_ramp.elements[1].position = 0.68
        L = nt.links.new
        L(tc.outputs["Object"], mp.inputs[0])
        L(mp.outputs[0], n.inputs["Vector"])
        L(n.outputs[0], r.inputs[0])
        L(r.outputs[0], b.inputs["Base Color"])
        if bump:
            bp = nt.nodes.new("ShaderNodeBump")
            bp.inputs["Strength"].default_value = bump
            bp.inputs["Distance"].default_value = 0.004
            L(n.outputs[0], bp.inputs["Height"])
            L(bp.outputs[0], b.inputs["Normal"])
    return m


def box(name, a, b, m, bevel=0.0):
    """axis-aligned box given in runtime coordinates"""
    c = [(p + q) / 2 for p, q in zip(a, b)]
    d = [abs(q - p) for p, q in zip(a, b)]
    bpy.ops.mesh.primitive_cube_add(size=1, location=B(*c))
    o = bpy.context.object
    o.name = name
    o.scale = (d[0], d[2], d[1])
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if bevel:
        k = o.modifiers.new("b", "BEVEL")
        k.width = bevel
        k.segments = 2
    o.data.materials.append(m)
    return o


def mesh(name, V, F, m, smooth=True):
    me = bpy.data.meshes.new(name)
    me.from_pydata([B(*v) for v in V], [], F)
    me.materials.append(m)
    if smooth:
        me.polygons.foreach_set("use_smooth", [True] * len(F))
    o = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(o)
    return o


def ribbon(V, F, p, d, L, w, droop, seg, twist=0.0):
    """bent tapering blade from p in direction d"""
    d = Vector(d).normalized()
    side = d.cross(Vector((0, 1, 0)))
    side = side.normalized() if side.length > 1e-4 else Vector((1, 0, 0))
    side.rotate(__import__("mathutils").Quaternion(d, twist))
    q = Vector(p)
    n0 = len(V)
    for i in range(seg + 1):
        t = i / seg
        hw = w * 0.5 * (math.sin(math.pi * min(1, 0.12 + 0.88 * t)) ** 0.7 if seg > 3 else 1 - t * 0.9)
        V.append(tuple(q - side * hw))
        V.append(tuple(q + side * hw))
        if i:
            k = n0 + 2 * i
            F.append((k - 2, k - 1, k + 1, k))
        q = q + d * (L / seg)
        d = (d + Vector((0, -droop / seg, 0))).normalized()


def build():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    random.seed(7)
    wood = [
        mat(f"wood{i}", c, 0.33, n, (6, 60, 6), 0.15)
        for i, (c, n) in enumerate(
            [
                ((0.30, 0.15, 0.065), (0.50, 0.29, 0.14)),
                ((0.36, 0.19, 0.085), (0.55, 0.33, 0.17)),
                ((0.25, 0.12, 0.05), (0.44, 0.24, 0.11)),
            ]
        )
    ]
    # mapping scale is (bx,by,bz): planks run along runtime z => stretch grain along by
    for w in wood:
        next(n for n in w.node_tree.nodes if n.type == "MAPPING").inputs["Scale"].default_value = (55, 4, 10)
    plaster = mat("plaster", (0.78, 0.75, 0.69), 0.9, (0.83, 0.80, 0.75), (3, 3, 3))
    frame = mat("frame", (0.045, 0.045, 0.05), 0.4)
    stone = mat("stone", (0.52, 0.46, 0.37), 0.8, (0.74, 0.68, 0.57), (9, 9, 9), 0.4)
    soil = mat("soil", (0.05, 0.07, 0.02), 1, (0.10, 0.11, 0.035), (20, 20, 20))
    leaf = mat("leaf", (0.05, 0.16, 0.035), 0.38, (0.11, 0.27, 0.06), (14, 14, 14))
    grass = mat("grass", (0.09, 0.20, 0.03), 0.6, (0.20, 0.32, 0.07), (5, 5, 5))
    pot = mat("pot", (0.42, 0.16, 0.08), 0.7, (0.52, 0.23, 0.12), (12, 12, 12))
    fence = mat("fence", (0.20, 0.13, 0.08), 0.8, (0.32, 0.22, 0.14), (30, 30, 3))
    x = -3.2
    i = 0
    while x < 3.2:  # planks 0.18 m, random end joints
        z = -random.random() * 1.8
        while z < 5.2:
            L = 1.8
            a, b = max(z, 0), min(z + L, 5.2)
            if b > a:
                box(
                    "plank",
                    (x + 0.0012, -0.02, a + 0.0012),
                    (x + 0.1788, 0, b - 0.0012),
                    wood[random.randrange(3)],
                    0.0012,
                )
            z += L
        x += 0.18
        i += 1
    box("subfloor", (-3.3, -0.05, 0), (3.3, -0.021, 5.2), frame)
    box("wallL", (-3.45, 0, 0), (-3.2, 2.9, 5.2), plaster)
    box("wallR", (3.2, 0, 0), (3.45, 2.9, 5.2), plaster)
    box("back", (-3.45, 0, 5.2), (3.45, 2.9, 5.45), plaster)
    box("ceil", (-3.45, 2.9, -0.25), (3.45, 3, 5.45), plaster)
    box("fl", (-3.45, -0.05, -0.25), (-1.3, 2.9, 0), plaster)
    box("fr", (1.3, -0.05, -0.25), (3.45, 2.9, 0), plaster)
    box("ft", (-1.3, 2.4, -0.25), (1.3, 2.9, 0), plaster)
    for a, b in (
        ((-1.3, 0, -0.17), (-1.24, 2.4, -0.08)),
        ((1.24, 0, -0.17), (1.3, 2.4, -0.08)),
        ((-1.3, 2.34, -0.17), (1.3, 2.4, -0.08)),
        ((-1.3, -0.02, -0.25), (1.3, 0.012, 0)),
    ):
        box("frame", a, b, frame, 0.004)
    for ix in range(-6, 6):  # limestone pavers
        for iz in range(3):
            box(
                "paver",
                (ix * 0.6 + 0.003, -0.07, -0.25 - (iz + 1) * 0.6 + 0.003),
                ((ix + 1) * 0.6 - 0.003, -0.02, -0.25 - iz * 0.6 - 0.003),
                stone,
                0.003,
            )
    box("ground", (-7, -0.2, -7), (7, -0.06, -0.25), soil)
    for k in range(70):
        box("pale", (-7 + k * 0.2 + 0.006, -0.1, -6.05), (-7 + (k + 1) * 0.2 - 0.006, 1.8, -6), fence)
    V, F = [], []
    for _ in range(9000):
        px, pz = random.uniform(-3.6, 3.6), random.uniform(-4.6, -2.08)
        a = random.uniform(0, 6.283)
        t = random.uniform(0.1, 0.6)
        ribbon(
            V,
            F,
            (px, -0.06, pz),
            (math.cos(a) * t, 1, math.sin(a) * t),
            random.uniform(0.05, 0.13),
            0.006,
            1.2,
            3,
        )
    mesh("grass", V, F, grass)
    prof = [(0.0, 0), (0.13, 0), (0.17, 0.3), (0.185, 0.32), (0.17, 0.325), (0.15, 0.28), (0, 0.28)]
    V, F = [], []
    N = 40
    for r, y in prof:
        for j in range(N):
            V.append((1.75 + r * math.cos(6.2832 * j / N), y, 1.0 + r * math.sin(6.2832 * j / N)))
    for r in range(len(prof) - 1):
        for j in range(N):
            F.append((r * N + j, r * N + (j + 1) % N, (r + 1) * N + (j + 1) % N, (r + 1) * N + j))
    mesh("pot", V, F, pot)
    V, F = [], []
    for k in range(46):
        a = k * 2.39996
        t = 0.15 + 0.75 * (k / 46)
        ribbon(
            V,
            F,
            (1.75 + 0.06 * math.cos(a), 0.28, 1.0 + 0.06 * math.sin(a)),
            (math.cos(a) * t, 1, math.sin(a) * t),
            random.uniform(0.55, 1.0),
            random.uniform(0.05, 0.085),
            1.6 * t + 0.4,
            12,
            random.uniform(-0.4, 0.4),
        )
    mesh("plant", V, F, leaf)
    az, el, d = sun.spec()
    L = bpy.data.lights.new("sun", "SUN")
    L.energy = 20.0
    L.angle = math.radians(0.53)
    L.color = (1, 0.93, 0.82)
    o = bpy.data.objects.new("sun", L)
    bpy.context.collection.objects.link(o)
    o.rotation_euler = Vector(B(*d)).to_track_quat("Z", "Y").to_euler()
    w = bpy.data.worlds.new("w")
    bpy.context.scene.world = w
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0.36, 0.58, 1, 1)
    w.node_tree.nodes["Background"].inputs[1].default_value = 2.2
