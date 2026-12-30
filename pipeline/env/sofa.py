"""The sofa's upholstery: tailored frame, boxed seat cushions, feather back cushions, scanned scatter cushions.
Cushions are sewn-panel surfaces: piped seams that stay straight, puckers that die away from the stitching, drag folds that run
from the corners and from where people sit. Run directly to swap the sofa in an existing build: sofa.py env.blend
"""

import sys, os
import numpy as np
from house import *
from mathutils import noise


def nz(a, b, s):
    return noise.noise(Vector((a, b, s)))


def fold(d, w):
    """One drag fold across its axis: a soft roll beside a sharper valley."""
    q = d / w
    return math.exp(-q * q) - 0.75 * math.exp(-((q - 1.05) ** 2) * 2.6)


def seat(name, x0, x1, z0, z1, yb, yt, seed, crown=0.022, dent=()):
    """Boxed cushion. Top panel, boxing strip and piping; y is the seam height at top (yt) and bottom (yb)."""
    g = "interior"
    rr = random.Random(seed)
    w, d = x1 - x0, z1 - z0
    cx, cz = (x0 + x1) / 2, (z0 + z1) / 2
    r = 0.045
    nx, ny = int(w / 0.0085), int(d / 0.0085)
    folds = []
    for sx, sz in ((-1, -1), (1, -1), (-1, 1), (1, 1)):  # corner drag folds
        for k in range(3):
            a = math.atan2(-sz * d, -sx * w) + rr.uniform(-0.55, 0.55)
            folds.append(
                (
                    sx * (w / 2 - 0.02),
                    sz * (d / 2 - 0.02),
                    a,
                    rr.uniform(0.13, 0.30),
                    rr.uniform(0.006, 0.011),
                    rr.uniform(0.003, 0.0068),
                    rr.uniform(-2.2, 2.2),
                )
            )
    for qx, qz, rad in dent:  # folds that run out of the sat-in hollow towards the seams
        for k in range(9):
            a = rr.uniform(0, 2 * math.pi)
            folds.append(
                (
                    qx - cx + 0.7 * rad * math.cos(a),
                    qz - cz + 0.7 * rad * math.sin(a),
                    a + rr.uniform(-0.5, 0.5),
                    rr.uniform(0.10, 0.22),
                    rr.uniform(0.007, 0.013),
                    rr.uniform(0.0025, 0.006),
                    rr.uniform(-2.5, 2.5),
                )
            )

    def plan(u, v):  # unit square to a rounded rectangle whose sides bow out slightly between the corners
        x, z = u * w / 2, v * d / 2
        hx, hz = w / 2 - r, d / 2 - r
        ex, ez = max(abs(x) - hx, 0), max(abs(z) - hz, 0)
        if ex > 0 and ez > 0:
            m = max(ex, ez)
            q = math.hypot(ex, ez)
            ex, ez = ex * m / q, ez * m / q
            x, z = math.copysign(hx + ex, x), math.copysign(hz + ez, z)
        b = 0.007
        return x + b * u * (1 - v * v), z + b * v * (1 - u * u)

    def top(u, v):
        x, z = plan(u, v)
        e = min((1 - abs(u)) * w / 2, (1 - abs(v)) * d / 2)
        h = crown * ((1 - abs(u) ** 3.2) * (1 - abs(v) ** 3.2)) ** 0.55
        s = x if (1 - abs(v)) * d < (1 - abs(u)) * w else z
        k = math.exp(-e / 0.020) * min(1, e / 0.006)
        h += k * (0.0022 * nz(s * 42, seed, 1.0) + 0.0015 * nz(s * 95, seed, 2.0))  # seam puckers
        for qx, qz, rad in dent:
            h -= 0.013 * math.exp(-((x + cx - qx) ** 2 + (z + cz - qz) ** 2) / (rad * rad))
        f = 0
        for fx, fz, a, L_, wd, am, cv in folds:
            c, s_ = math.cos(a), math.sin(a)
            px, pz = x - fx, z - fz
            t = (px * c + pz * s_) / L_
            if -0.2 < t < 1.2:
                f += (
                    am
                    * fold(-px * s_ + pz * c - cv * L_ * 0.12 * t * t, wd * (1 + t))
                    * max(0, math.sin(math.pi * min(max((t + 0.2) / 1.4, 0), 1))) ** 1.2
                )
        return (
            x,
            z,
            h
            + f * min(1, e / 0.03)
            + 0.0028 * nz(x * 4.2, z * 4.2, seed)
            + 0.0011 * nz(x * 13, z * 13, seed + 0.5),
        )

    bm = bmesh.new()
    uv = bm.loops.layers.uv.verify()
    ou, ov = rr.random(), rr.random()
    T_ = [[None] * (nx + 1) for _ in range(ny + 1)]
    for j in range(ny + 1):
        for i in range(nx + 1):
            x, z, h = top(2 * i / nx - 1, 2 * j / ny - 1)
            T_[j][i] = bm.verts.new(P(cx + x, yt + h, cz + z))
    for j in range(ny):
        for i in range(nx):
            f = bm.faces.new((T_[j][i], T_[j + 1][i], T_[j + 1][i + 1], T_[j][i + 1]))
            for l in f.loops:
                l[uv].uv = (l.vert.co.x + ou, l.vert.co.y + ov)
    ring = (
        [(i, 0) for i in range(nx)]
        + [(nx, j) for j in range(ny)]
        + [(i, ny) for i in range(nx, 0, -1)]
        + [(0, j) for j in range(ny, 0, -1)]
    )
    pts = [T_[j][i].co.copy() for i, j in ring]
    n = len(pts)
    L = [0]
    for k in range(n):
        L.append(L[-1] + (pts[(k + 1) % n] - pts[k]).length)
    nr = []
    for k in range(n):
        t = pts[(k + 1) % n] - pts[k - 1]
        q = Vector((t.y, -t.x, 0)).normalized()
        q = q if q.dot(pts[k] - P(cx, yt, cz)) > 0 else -q
        nr.append(q)
    M = 9
    rows = []
    for m in range(M + 1):
        t = m / M
        row = []
        for k in range(n):
            s = L[k]
            bul = math.sin(math.pi * t)
            o = 0.010 * bul + bul * (
                0.0035 * nz(s * 7, t * 1.5, seed + 3) + 0.0022 * nz(s * 30, t * 1.2, seed + 4)
            )
            p = pts[k] + nr[k] * o
            p.z = pts[k].z * (1 - t) + (yb + 0.0012 * nz(s * 9, 0, seed + 5)) * t
            row.append(bm.verts.new(p))
        rows.append(row)
    for m in range(M):
        for k in range(n):
            k2 = (k + 1) % n
            f = bm.faces.new((rows[m][k], rows[m][k2], rows[m + 1][k2], rows[m + 1][k]))
            for l, (a, b) in zip(f.loops, ((k, m), (k + 1, m), (k + 1, m + 1), (k, m + 1))):
                l[uv].uv = (L[a] + ou, (yt - yb) * b / M + ov + 0.3)
    bmesh.ops.recalc_face_normals(bm, faces=[f for f in bm.faces])
    ob = finish(name, bm, "linen", g, True)
    ob.data.update()
    # make sure the open shell faces outwards
    c = ob.data.polygons[0].normal.z
    if c < 0:
        ob.data.flip_normals()
    for off, nm in ((0.0, "pipe"), (yb - yt, "pipeb")):
        p = [(q.x + nr[k].x * 0.002, q.z + off + 0.0004, -q.y - nr[k].y * 0.002) for k, q in enumerate(pts)]
        p = p[::2]
        p += p[:2]
        tube(
            name + "_" + nm,
            p,
            0.0042,
            "linen",
            g,
            n=8,
            caps=False,
            rad=[0.0042 + 0.0003 * nz(i * 0.4, seed, 7) for i in range(len(p))],
        )
    return ob


def pillow(name, c, w, h, T, mat, seed, lean, yaw, roll=0.0, floor=None, wall=None, slump=0.02):
    """Knife-edge feather cushion standing on its long edge: local x across, y up, z thickness (front is -z)."""
    g = "interior"
    rr = random.Random(seed)
    nx, ny = int(w / 0.0095), int(h / 0.0095)
    F = []
    for sx, sy in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
        for k in range(5):
            a = math.atan2(-sy * h, -sx * w * 0.7) + rr.uniform(-0.65, 0.65)
            F.append(
                (
                    sx * w * 0.47,
                    sy * h * 0.46,
                    a,
                    rr.uniform(0.12, 0.30),
                    rr.uniform(0.008, 0.015),
                    rr.uniform(0.005, 0.012),
                    rr.uniform(-2, 2),
                )
            )
    for k in range(6):
        F.append(
            (
                rr.uniform(-0.38, 0.38) * w,
                -h * 0.42,
                math.pi / 2 + rr.uniform(-0.7, 0.7),
                rr.uniform(0.12, 0.24),
                rr.uniform(0.009, 0.016),
                rr.uniform(0.004, 0.009),
                rr.uniform(-2, 2),
            )
        )
    for k in range(5):
        F.append(
            (
                rr.uniform(-0.38, 0.38) * w,
                h * 0.44,
                -math.pi / 2 + rr.uniform(-0.7, 0.7),
                rr.uniform(0.08, 0.18),
                rr.uniform(0.008, 0.013),
                rr.uniform(0.003, 0.008),
                rr.uniform(-2, 2),
            )
        )
    R3 = Matrix.Rotation(yaw, 3, "Z") @ Matrix.Rotation(-lean, 3, "X") @ Matrix.Rotation(roll, 3, "Y")
    C = P(*c)

    def edge(u, v):
        x = u * w / 2 * (1 - 0.030 * (1 - v * v))
        y = v * h / 2 * (1 - (0.055 if v > 0 else 0.018) * (1 - u * u))
        y -= slump * max(v, 0) ** 2 * (1 - u * u) * (0.8 + 0.5 * nz(u * 1.7, seed, 9))
        return x, y

    def pt(u, v, sd):
        x, y = edge(u, v)
        a = max((1 - abs(u) ** 2.5) * (1 - abs(v) ** 2.5), 0)
        low = 1 + 0.22 * max(-v, 0) - 0.18 * max(v, 0)
        t = T / 2 * a**0.46 * low
        e = min((1 - abs(u)) * w / 2, (1 - abs(v)) * h / 2)
        s = x if (1 - abs(v)) * h < (1 - abs(u)) * w else y
        f = (
            math.exp(-e / 0.022)
            * min(1, e / 0.006)
            * (0.0032 * nz(s * 38, seed + sd, 1.0) + 0.002 * nz(s * 85, seed + sd, 2.0))
        )
        for fx, fy, an, L_, wd, am, cv in F:
            c_, s_ = math.cos(an), math.sin(an)
            px, py = x - fx, y - fy
            q = (px * c_ + py * s_) / L_
            if -0.2 < q < 1.2:
                f += (
                    am
                    * fold(-px * s_ + py * c_ - cv * L_ * 0.12 * q * q, wd * (1 + q))
                    * max(0, math.sin(math.pi * min(max((q + 0.2) / 1.4, 0), 1))) ** 1.2
                    * min(1, e / 0.025)
                )
        t += f + min(1, e / 0.05) * (
            0.007 * nz(x * 5 + sd, y * 5, seed) + 0.0025 * nz(x * 14 + sd, y * 14, seed)
        )
        p = R3 @ Vector((x, (t if sd < 0 else -t), y)) + C
        if floor is not None:
            k = 0.012
            q = p.z - floor
            p.z = floor + 0.5 * (q + math.sqrt(q * q + k * k))
        if wall is not None:
            k = 0.012
            q = -p.y - wall
            p.y = -(wall + 0.5 * (q - math.sqrt(q * q + k * k)))
        return p

    bm = bmesh.new()
    uv = bm.loops.layers.uv.verify()
    ou = rr.random()
    V = {}

    def vt(i, j, sd):
        if i in (0, nx) or j in (0, ny):
            sd = 0
        if (i, j, sd) not in V:
            V[i, j, sd] = bm.verts.new(pt(2 * i / nx - 1, 2 * j / ny - 1, sd or 1))
        return V[i, j, sd]

    for sd in (-1, 1):
        for j in range(ny):
            for i in range(nx):
                q = ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))
                q = q if sd < 0 else q[::-1]
                f = bm.faces.new([vt(a, b, sd) for a, b in q])
                for l, (a, b) in zip(f.loops, q):
                    l[uv].uv = (a / nx * w + ou + sd, b / ny * h + ou)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    ring = (
        [(i, 0) for i in range(nx)]
        + [(nx, j) for j in range(ny)]
        + [(i, ny) for i in range(nx, 0, -1)]
        + [(0, j) for j in range(ny, 0, -1)]
    )
    p = [V[i, j, 0].co.copy() for i, j in ring]
    p = [(q.x, q.z, -q.y) for q in p][::2]
    p += p[:2]
    tube(name + "_pipe", p, 0.0040, mat, g, n=8, caps=False)
    return finish(name, bm, mat, g, True)


def scanned(name, which, at, size, mat, yaw, lean, roll):
    """Poly Haven throw pillow, laid flat by its principal axes, scaled, re-covered and posed."""
    with bpy.data.libraries.load(B + "models/throw_pillows_01/throw_pillows_01.blend") as (s, d):
        d.objects = [which]
    o = d.objects[0]
    col("interior").objects.link(o)
    bpy.context.view_layer.update()
    m = o.modifiers.new("s", "SUBSURF")
    m.levels = m.render_levels = 1
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(o.evaluated_get(dg))
    M = np.array(o.matrix_world)
    bpy.data.objects.remove(o)
    c = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", c)
    c = c.reshape(-1, 3) @ M[:3, :3].T
    c -= c.mean(0)
    _, _, Vt = np.linalg.svd(c[::3], full_matrices=False)
    # in-plane axes from the corners: rotate until the bounding box is smallest
    n = Vt[2]
    a = Vt[0]
    b = np.cross(n, a)
    best = min(
        (np.ptp(c @ (a * math.cos(t) + b * math.sin(t))) * np.ptp(c @ (b * math.cos(t) - a * math.sin(t))), t)
        for t in np.linspace(0, math.pi / 2, 91)
    )[1]
    X = a * math.cos(best) + b * math.sin(best)
    Y = np.cross(n, X)
    q = np.stack([c @ X, c @ n, c @ Y], 1)
    k = size / np.percentile(np.ptp(q, axis=0)[[0, 2]], 50)
    q = q * k
    print(name, q.shape, np.ptp(q, axis=0).round(3))
    if np.linalg.det(np.stack([X, n, Y])) < 0:
        q[:, 1] *= -1
    hx, hy = np.percentile(np.abs(q[:, 0]), 99.5), np.percentile(np.abs(q[:, 2]), 99.5)
    w = np.clip((np.abs(q[:, 0]) / hx - 0.62) / 0.38, 0, 1.3) * np.clip(
        (np.abs(q[:, 2]) / hy - 0.62) / 0.38, 0, 1.3
    )
    q[:, [0, 2]] *= (1 - 0.17 * w)[:, None]  # filled corners, not horns
    uvl = me.uv_layers[0]
    li = np.empty(len(me.loops), np.int32)
    me.loops.foreach_get("vertex_index", li)
    tx = np.empty(len(me.loops) * 2, np.float32)
    uvl.data.foreach_get("uv", tx)
    st = np.array([p.loop_start for p in me.polygons])
    area = lambda P_: np.abs(np.cross(P_[st + 1] - P_[st], P_[st + 2] - P_[st])).reshape(len(st), -1)
    t3 = np.c_[tx.reshape(-1, 2), np.zeros(len(li))]
    sc = math.sqrt(np.linalg.norm(area(q[li]), axis=1).sum() / np.linalg.norm(area(t3), axis=1).sum())
    uvl.data.foreach_set("uv", tx * sc)  # keep the scan's low-distortion chart, in metres
    for u in list(me.uv_layers)[1:]:
        me.uv_layers.remove(u)
    R3 = np.array(
        Matrix.Rotation(yaw, 3, "Z") @ Matrix.Rotation(-lean, 3, "X") @ Matrix.Rotation(roll, 3, "Y")
    )
    q = q @ R3.T
    q[:, 2] -= q[:, 2].min()
    q += np.array(P(*at))
    me.vertices.foreach_set("co", q.astype(np.float32).ravel())
    me.update()
    for i in range(len(me.polygons)):
        me.polygons[i].material_index = 0
    return finish_me(name, me, mat, "interior", True)


def frame():
    """Upholstered frame: close-fitted panels, piped fronts, a tailored base rail with a shadow gap."""
    g = "interior"
    x0, x1 = -2.3, 0.3
    z0, z1 = 3.80, 4.80
    box("sofa_base", (x0 + 0.02, 0.10, z0 + 0.03), (x1 - 0.02, 0.27, z1 - 0.02), "linen", g, bev=0.010, seg=4)
    for x in (x0 + 0.14, x1 - 0.14):
        for z in (z0 + 0.12, z1 - 0.12):
            box("sofa_leg", (x - 0.03, 0, z - 0.03), (x + 0.03, 0.10, z + 0.03), "walnut", g, bev=0.003)

    def pad(n, a, b, bv):
        o = box(n, a, b, "linen", g, bev=bv, seg=5)
        bm = bmesh.new()
        bm.from_mesh(o.data)
        for ax in range(3):
            lo = min(v.co[ax] for v in bm.verts)
            hi = max(v.co[ax] for v in bm.verts)
            k = int((hi - lo) / 0.022)
            for i in range(1, k):
                no = Vector((0, 0, 0))
                no[ax] = 1
                bmesh.ops.bisect_plane(
                    bm,
                    geom=bm.verts[:] + bm.edges[:] + bm.faces[:],
                    plane_co=no * (lo + (hi - lo) * i / k),
                    plane_no=no,
                )
        bm.normal_update()
        for v in bm.verts:
            p = v.co
            v.co = p + v.normal * (
                0.0075 * nz(p.x * 4, p.y * 4, p.z * 4 + len(n))
                + 0.0035 * nz(p.x * 11, p.y * 9, p.z * 9)
                + 0.0022 * nz(p.x * 6, p.y * 6, p.z * 28)
            )
            v.co.z -= 0.010 * max(0, v.normal.z) * (0.6 + nz(p.x * 2.2, p.y * 2.6, 3.0))
        bm.to_mesh(o.data)
        bm.free()
        return o

    pad("arm_l", (x0, 0.10, z0 + 0.02), (x0 + 0.20, 0.62, z1), 0.022)
    pad("arm_r", (x1 - 0.20, 0.10, z0 + 0.02), (x1, 0.62, z1), 0.022)
    pad("sofa_back", (x0 + 0.02, 0.10, z1 - 0.19), (x1 - 0.02, 0.78, z1), 0.026)
    for a, b in ((x0, x0 + 0.20), (x1 - 0.20, x1)):  # piping round the arm fronts
        i = 0.012
        r = 0.018
        z = z0 + 0.0205
        q = []
        for cx, cy, s in (
            (a + i + r, 0.10 + i + r, math.pi),
            (b - i - r, 0.10 + i + r, 1.5 * math.pi),
            (b - i - r, 0.62 - i - r, 0),
            (a + i + r, 0.62 - i - r, 0.5 * math.pi),
        ):
            q += [
                (cx + r * math.cos(s + t * math.pi / 2 / 5), cy + r * math.sin(s + t * math.pi / 2 / 5), z)
                for t in range(6)
            ]
        tube("arm_pipe", q + q[:2], 0.0042, "linen", g, n=8, caps=False)


def seams():
    """Welted seams where the panels of the arms and back are sewn together; each follows the padded surface it lies on."""
    from mathutils.bvhtree import BVHTree

    g = "interior"
    dg = bpy.context.evaluated_depsgraph_get()
    x0, x1 = -2.3, 0.3
    z0, z1 = 3.80, 4.80

    def run(ob, pts):
        t = BVHTree.FromObject(bpy.data.objects[ob], dg)
        q = []
        for a, b in zip(pts, pts[1:]):
            n = max(2, int(math.dist(a, b) / 0.018))
            for i in range(n):
                u = i / n
                h = t.find_nearest(P(*[a[k] + (b[k] - a[k]) * u for k in range(3)]))
                q.append(h[0] + h[1] * 0.0008)
        tube("sofa_seam", [(p.x, p.z, -p.y) for p in q], 0.0036, "linen", g, n=8, caps=False)

    for ob, a, b in (("arm_l", x0, x0 + 0.20), ("arm_r", x1 - 0.20, x1)):
        for x in (a, b):
            run(ob, [(x, 0.62, z0 + 0.03), (x, 0.62, z1 - 0.01)])
        run(ob, [(a, 0.62, z1), (a, 0.12, z1)])
        run(ob, [(b, 0.62, z1), (b, 0.12, z1)])
    run("sofa_back", [(x0 + 0.02, 0.78, z1 - 0.19), (x1 - 0.02, 0.78, z1 - 0.19)])
    run("sofa_back", [(x0 + 0.02, 0.78, z1), (x1 - 0.02, 0.78, z1)])
    for x in (-1.0,):
        run("sofa_back", [(x, 0.78, z1 - 0.18), (x, 0.78, z1), (x, 0.12, z1)])


def drape():
    """Wool throw: the resting shape of a simulated sheet (throw.py), thickened, with a knotted fringe along both short ends."""
    g = "interior"
    d = np.load(os.path.join(os.path.dirname(os.path.abspath(__file__)), "throw.npz"))
    co = d["co"]
    F = d["faces"]
    uv = d["uv"]
    bm = bmesh.new()
    L = bm.loops.layers.uv.verify()
    V = [bm.verts.new(p) for p in co.tolist()]
    for f in F.tolist():
        q = bm.faces.new([V[a] for a in f])
        for l, a in zip(q.loops, f):
            l[L].uv = uv[a].tolist()
    o = finish("drape", bm, "linen_throw", g, True)
    m = o.modifiers.new("s", "SUBSURF")
    m.levels = m.render_levels = 1
    m = o.modifiers.new("so", "SOLIDIFY")
    m.thickness = 0.0035
    m.offset = 0
    subsurf_apply(o)
    nz_ = int(round(uv[:, 1].max() / max(uv[1, 1], 1e-9))) + 1
    nx_ = len(co) // nz_
    rr = random.Random(8)
    for e, s in ((0, 1), (nx_ - 1, -1)):
        A = co[e * nz_ : (e + 1) * nz_]
        I = co[(e + 2 * s) * nz_ : (e + 2 * s + 1) * nz_]
        for k in range(1, nz_ - 1):
            a = A[k]
            out = a - I[k]
            out /= np.linalg.norm(out) + 1e-9
            p = a.copy()
            pts = [p.copy()]
            v = out * 0.011
            for t in range(4):
                v = v + np.array([rr.gauss(0, 0.0012), rr.gauss(0, 0.0012), -0.0055])
                v *= 0.011 / np.linalg.norm(v)
                p = p + v
                pts.append(p.copy())
            floor = 0.449 if (e == 0 and a[0] < 0.09) else -9
            tube("fringe", [(q[0], max(q[2], floor), -q[1]) for q in pts], 0.0013, "linen_throw", g, n=5)


def upholstery():
    x0, x1 = -2.3, 0.3
    xm = -1.0
    a, b = x0 + 0.205, x1 - 0.205
    frame()
    seams()
    drape()
    seat("seat0", a, xm - 0.003, 3.775, 4.615, 0.274, 0.424, 11, dent=((-1.62, 4.20, 0.19),))
    seat("seat1", xm + 0.003, b, 3.772, 4.615, 0.274, 0.426, 12, dent=((-0.42, 4.22, 0.20),))
    w = xm - a
    pillow(
        "back0",
        (a + w / 2 + 0.004, 0.665, 4.485),
        w - 0.01,
        0.50,
        0.21,
        "linen",
        21,
        0.23,
        0.012,
        0.006,
        floor=0.436,
        wall=4.612,
    )
    pillow(
        "back1",
        (b - w / 2 - 0.004, 0.660, 4.480),
        w - 0.014,
        0.50,
        0.22,
        "linen",
        22,
        0.26,
        -0.02,
        -0.012,
        floor=0.438,
        wall=4.612,
        slump=0.032,
    )
    scanned(
        "throw_cush0",
        "throw_pillows_01_pillow01",
        (-0.13, 0.415, 4.20),
        0.46,
        "linen_grey",
        -0.10,
        0.44,
        0.05,
    )
    scanned(
        "throw_cush1", "throw_pillows_01_pillow01", (-0.60, 0.412, 4.15), 0.47, "linen_grey", 0.22, 0.46, 1.52
    )


OLD = ("sofa_", "arm_l", "arm_r", "seat0", "seat1", "back0", "back1", "throw_cush", "drape", "fringe")


def swap():
    for o in list(bpy.data.objects):
        if o.type == "MESH" and o.name.startswith(OLD) or o.name.startswith("arm_pipe"):
            bpy.data.objects.remove(o)
    for n in ("interior",):
        if bpy.data.collections.get(n):
            COL[n] = bpy.data.collections[n]
    upholstery()


if __name__ == "__main__":
    from look import *

    bpy.ops.wm.open_mainfile(filepath=B + sys.argv[1])
    swap()
    if "save" in sys.argv:
        bpy.ops.wm.save_mainfile(compress=True)
    else:
        for o in list(bpy.context.scene.collection.objects):
            bpy.data.objects.remove(o)
        shade()
        lights()
        setup(800, 450, 24)
        cam((-1.6, 1.35, 2.35), (-0.95, 0.5, 4.4), 50)
        bpy.context.scene.view_settings.exposure = 0.9
        shot("/tmp/sofa_a.jpg")
        cam((0.9, 1.5, 2.4), (-0.9, 0.45, 4.3), 60)
        shot("/tmp/sofa_b.jpg")
