"""Geometry helpers. All arguments are in the runtime frame (x right, y up, -z garden); P() maps to Blender."""

import bpy, bmesh, math, random, numpy as np
from mathutils import Vector, Matrix

R = random.Random(7)


def P(x, y, z):
    return Vector((x, -z, y))


COL = {}


def col(n):
    if n not in COL:
        c = bpy.data.collections.new(n)
        bpy.context.scene.collection.children.link(c)
        COL[n] = c
    return COL[n]


def finish(name, bm, mat, group, smooth=False, tint=(1, 1, 1), lm=True):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    return finish_me(name, me, mat, group, smooth, tint, lm)


def finish_me(name, me, mat, group, smooth=False, tint=(1, 1, 1), lm=True):
    ob = bpy.data.objects.new(name, me)
    col(group).objects.link(ob)
    me.materials.clear()
    me.materials.append(MAT(mat))
    if me.uv_layers:
        me.uv_layers[0].name = "UVMap"
    for p in me.polygons:
        p.use_smooth = smooth
    a = (
        me.color_attributes.new("tint", "FLOAT_COLOR", "CORNER")
        if "tint" not in me.color_attributes
        else me.color_attributes["tint"]
    )
    a.data.foreach_set("color", np.tile(np.array([*tint, 1], np.float32), len(me.loops)))
    ob["lm"] = lm
    ob["mat"] = mat
    return ob


_M = {}


def MAT(n):
    if n not in _M:
        _M[n] = bpy.data.materials.get(n) or bpy.data.materials.new(n)
    return _M[n]


def boxuv(bm, off=(0, 0), rot=0, axis=None):
    uv = bm.loops.layers.uv.verify()
    bm.normal_update()
    c, s = math.cos(rot), math.sin(rot)
    for f in bm.faces:
        n = f.normal
        a = axis if axis is not None else max(range(3), key=lambda i: abs(n[i]))
        for l in f.loops:
            p = l.vert.co
            u, v = ((p.y, p.z), (p.x, p.z), (p.x, p.y))[a]
            l[uv].uv = (c * u - s * v + off[0], s * u + c * v + off[1])


def box(
    name,
    a,
    b,
    mat,
    group="interior",
    bev=0.003,
    seg=2,
    rot=0,
    tint=(1, 1, 1),
    jit=0,
    skip=(),
    uvo=None,
    yaw=0,
    smooth=True,
):
    """a,b opposite corners in runtime coords. rot rotates the texture (pi/2 = grain along the other axis)."""
    lo = [min(a[i], b[i]) for i in range(3)]
    hi = [max(a[i], b[i]) for i in range(3)]
    c = P(*[(lo[i] + hi[i]) / 2 for i in range(3)])
    d = (hi[0] - lo[0], hi[2] - lo[2], hi[1] - lo[1])
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1)
    bmesh.ops.scale(bm, vec=d, verts=bm.verts)
    bev = min(bev, min(d) * 0.45)
    if bev > 0:
        bmesh.ops.bevel(bm, geom=bm.edges[:], offset=bev, segments=seg, affect="EDGES", profile=0.6)
    if skip:  # runtime axis signs to drop, e.g. '-y'
        ax = {"x": (0, 1), "y": (2, 1), "z": (1, -1)}
        kill = []
        for s in skip:
            i, sg = ax[s[1]]
            sg *= 1 if s[0] == "+" else -1
            bm.normal_update()
            kill += [f for f in bm.faces if f.normal[i] * sg > 0.9]
        bmesh.ops.delete(bm, geom=list(set(kill)), context="FACES")
    boxuv(bm, uvo or (R.random() * 3, R.random() * 3), rot)
    M = Matrix.Translation(c + Vector((0, 0, 0))) @ Matrix.Rotation(yaw + (R.random() - 0.5) * jit, 4, "Z")
    bm.transform(M)
    ob = finish(name, bm, mat, group, smooth, tint)
    if smooth:
        sharp(ob)
    return ob


def sharp(ob, ang=40):
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    for e in bm.edges:
        if len(e.link_faces) == 2 and e.calc_face_angle(0) > math.radians(ang):
            e.smooth = False
    bm.to_mesh(ob.data)
    bm.free()


def tube(name, pts, r, mat, group="interior", n=16, caps=True, rad=None, tint=(1, 1, 1), lm=True, vs=1.0):
    """Swept tube through runtime points, parallel transport frame, UV in metres."""
    p = [P(*q) for q in pts]
    bm = bmesh.new()
    uv = bm.loops.layers.uv.verify()
    T = (p[1] - p[0]).normalized()
    N = T.orthogonal().normalized()
    rings = []
    L = [0]
    for i in range(len(p)):
        t = ((p[min(i + 1, len(p) - 1)] - p[max(i - 1, 0)])).normalized()
        N = (N - t * N.dot(t)).normalized()
        B = t.cross(N)
        rr = rad[i] if rad else r
        rings.append(
            [
                bm.verts.new(
                    p[i] + (N * math.cos(2 * math.pi * k / n) + B * math.sin(2 * math.pi * k / n)) * rr
                )
                for k in range(n)
            ]
        )
        if i:
            L.append(L[-1] + (p[i] - p[i - 1]).length)
    for i in range(len(p) - 1):
        for k in range(n):
            f = bm.faces.new((rings[i][k], rings[i][(k + 1) % n], rings[i + 1][(k + 1) % n], rings[i + 1][k]))
            c = 2 * math.pi * r * vs
            for l, (a, b) in zip(f.loops, ((k, i), (k + 1, i), (k + 1, i + 1), (k, i + 1))):
                l[uv].uv = (a / n * c, L[b])
    if caps:
        bm.faces.new(rings[0][::-1])
        bm.faces.new(rings[-1])
    ob = finish(name, bm, mat, group, True, tint, lm)
    sharp(ob, 50)
    return ob


def lathe(name, prof, at, mat, group="interior", n=48, tint=(1, 1, 1), lm=True):
    """prof: [(radius,height)], revolved about the vertical axis at runtime position at."""
    bm = bmesh.new()
    uv = bm.loops.layers.uv.verify()
    rings = []
    for r, h in prof:
        rings.append(
            [
                bm.verts.new(
                    P(
                        at[0] + r * math.cos(2 * math.pi * k / n),
                        at[1] + h,
                        at[2] + r * math.sin(2 * math.pi * k / n),
                    )
                )
                for k in range(n)
            ]
            if r > 1e-5
            else [bm.verts.new(P(at[0], at[1] + h, at[2]))]
        )
    s = [0]
    for i in range(1, len(prof)):
        s.append(s[-1] + math.hypot(prof[i][0] - prof[i - 1][0], prof[i][1] - prof[i - 1][1]))
    for i in range(len(prof) - 1):
        A, B = rings[i], rings[i + 1]
        for k in range(n):
            q = [
                (A[k % len(A)], k, i),
                (A[(k + 1) % len(A)], k + 1, i),
                (B[(k + 1) % len(B)], k + 1, i + 1),
                (B[k % len(B)], k, i + 1),
            ]
            v = []
            for t in q:
                if t[0] not in [x[0] for x in v]:
                    v.append(t)
            if len(v) < 3:
                continue
            f = bm.faces.new([t[0] for t in v])
            for l, t in zip(f.loops, v):
                l[uv].uv = (t[1] / n * 2 * math.pi * max(prof[i][0], prof[i + 1][0]), s[t[2]])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ob = finish(name, bm, mat, group, True, tint, lm)
    sharp(ob, 35)
    return ob


def grid(name, nx, ny, fn, uvf, mat, group, smooth=True, tint=(1, 1, 1), lm=True):
    bm = bmesh.new()
    uv = bm.loops.layers.uv.verify()
    V = [[bm.verts.new(P(*fn(i / nx, j / ny))) for i in range(nx + 1)] for j in range(ny + 1)]
    for j in range(ny):
        for i in range(nx):
            f = bm.faces.new((V[j][i], V[j][i + 1], V[j + 1][i + 1], V[j + 1][i]))
            for l, (a, b) in zip(f.loops, ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))):
                l[uv].uv = uvf(a / nx, b / ny)
    return finish(name, bm, mat, group, smooth, tint, lm)


def settle(
    ob,
    frames,
    colliders,
    pin=None,
    press=0,
    mass=0.3,
    stiff=15,
    bend=0.5,
    shrink=0,
    qual=6,
    dist=0.006,
    selfc=False,
):
    """Blender cloth simulation, applied to the mesh."""
    sc = bpy.context.scene
    mods = []
    for c in colliders:
        m = c.modifiers.new("col", "COLLISION")
        c.collision.thickness_outer = dist
        c.collision.cloth_friction = 12
        mods.append((c, m))
    m = ob.modifiers.new("cloth", "CLOTH")
    s = m.settings
    s.quality = qual
    s.mass = mass
    s.tension_stiffness = s.compression_stiffness = stiff
    s.shear_stiffness = stiff * 0.5
    s.bending_stiffness = bend
    s.shrink_min = shrink
    s.air_damping = 2
    if press:
        s.use_pressure = True
        s.uniform_pressure_force = press
        s.use_internal_springs = False
    if pin:
        s.vertex_group_mass = pin
    m.collision_settings.distance_min = dist
    m.collision_settings.use_self_collision = selfc
    m.collision_settings.self_distance_min = dist
    m.point_cache.frame_end = frames
    for f in range(1, frames + 1):
        sc.frame_set(f)
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    ob.modifiers.remove(m)
    for c, mm in mods:
        c.modifiers.remove(mm)
    old = ob.data
    ob.data = me
    sc.frame_set(1)
    return ob
