"""The kitchen towel: a cotton cloth hung over the oven bar with Blender's cloth solver, so its folds and hem follow from its weight.
Usage: towel.py out.npz [frames]   (arrays: co, faces, uv; Blender coordinates)"""

import sys, math, time
import numpy as np, bpy
from mathutils import noise, Vector

WID, LEN, FRONT = 0.50, 0.72, 0.41
NU, NV = 80, 116
X0, W = 2.150, 0.33
YB, ZB, RB = -6.362, 1.150, 0.0075
DOOR = -6.398  # the bar and the oven door


def pose(u, v):
    """Start: gathered loosely by hand, already over the bar, the front longer than the back."""
    s = v * LEN - (LEN - FRONT)
    r = RB + 0.004
    h = math.pi * r / 2
    g = 0.010 * math.sin(u * math.tau * 2.3 + 1.1 * math.sin(v * 2.4) + 0.5) + 0.005 * math.sin(
        u * math.tau * 4.1 - v * 2.0
    )
    k = min(1, max(0, abs(s) - h) / 0.10)
    x = (
        X0
        + (u - 0.5) * W * (1 - 0.06 * k)
        + 0.012 * (v - 0.5) * k
        + 0.004 * noise.noise(Vector((u * 4, v * 5, 3)))
    )
    if abs(s) < h:
        a = s / r
        return (x, YB + r * math.sin(a), ZB + r * math.cos(a))
    return (
        x,
        YB + math.copysign(r, s) + (k * (g + 0.014) if s > 0 else -k * 0.006 + 0.3 * k * g),
        ZB - (abs(s) - h),
    )


def main(out, n=60):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    s = bpy.context.scene
    bpy.ops.mesh.primitive_cylinder_add(
        vertices=32, radius=RB, depth=0.9, location=(X0, YB, ZB), rotation=(0, math.pi / 2, 0)
    )
    bar = bpy.context.object
    bpy.ops.mesh.primitive_cube_add(size=1, location=(X0, DOOR - 0.05, 0.8))
    door = bpy.context.object
    door.scale = (1.2, 0.1, 1.4)
    for o in (bar, door):
        o.modifiers.new("c", "COLLISION")
        o.collision.thickness_outer = 0.0015
        o.collision.cloth_friction = 40
        o.collision.damping = 0.4
    UV = [(i / NU, j / NV) for i in range(NU + 1) for j in range(NV + 1)]
    w = NV + 1
    F = [
        (i * w + j, i * w + j + 1, (i + 1) * w + j + 1, (i + 1) * w + j) for i in range(NU) for j in range(NV)
    ]
    me = bpy.data.meshes.new("towel")
    me.from_pydata([pose(*q) for q in UV], [], F)
    o = bpy.data.objects.new("towel", me)
    s.collection.objects.link(o)
    o.shape_key_add(name="Basis")
    r = o.shape_key_add(name="rest")
    for q, (a, b) in zip(r.data, UV):
        q.co = (a * WID, b * LEN, 0)
    r.value = 0
    c = o.modifiers.new("cloth", "CLOTH")
    st = c.settings
    st.rest_shape_key = r
    st.quality = 8
    st.mass = 0.25
    st.air_damping = 2.0
    st.tension_stiffness = 20
    st.compression_stiffness = 14
    st.shear_stiffness = 5
    st.bending_stiffness = 0.12
    st.tension_damping = 8
    st.bending_damping = 0.5
    k = c.collision_settings
    k.collision_quality = 4
    k.distance_min = 0.0015
    k.use_self_collision = True
    k.self_distance_min = 0.002
    k.friction = 40
    c.point_cache.frame_start = 1
    c.point_cache.frame_end = s.frame_end = n
    t = time.time()
    last = None
    for f in range(1, n + 1):
        s.frame_set(f)
        if f % 10 == 0:
            e = o.evaluated_get(bpy.context.evaluated_depsgraph_get())
            q = np.empty(len(me.vertices) * 3, np.float32)
            e.data.vertices.foreach_get("co", q)
            q = q.reshape(-1, 3)
            print(
                "TOWEL",
                f,
                round(time.time() - t),
                "s",
                q.min(0).round(3),
                q.max(0).round(3),
                "moved mm",
                None if last is None else round(float(np.abs(q - last).max() * 1000), 1),
                flush=True,
            )
            last = q
    np.savez_compressed(
        out,
        co=last,
        faces=np.array(F),
        uv=np.array([(a * WID / 0.34 * 0.85 * 0.68, b * LEN / 0.92 * 0.34 * 2.2) for a, b in UV], np.float32),
    )


if __name__ == "__main__":
    main(sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 60)
