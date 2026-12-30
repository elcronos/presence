"""The wool throw: a real sheet dropped over the sofa arm with Blender's cloth solver, so it folds, sags and pools by itself.
Usage: throw.py env.blend out.npz   (arrays: co, faces, uv; Blender coordinates)"""

import sys, math, random
import numpy as np
from look import *
from mathutils import noise, Vector

LEN, WID = 1.16, 0.74
NX, NZ = 112, 72  # metres of cloth across the arm and along it


def main(src, out):
    bpy.ops.wm.open_mainfile(filepath=src)
    s = bpy.context.scene
    keep = [
        o
        for o in bpy.data.objects
        if o.type == "MESH" and o.name.split(".")[0] in ("arm_r", "seat1", "back1", "throw_cush0")
    ]
    print("colliders", [o.name for o in keep])
    for o in list(bpy.data.objects):
        if o not in keep:
            bpy.data.objects.remove(o)
    for o in keep:
        o.hide_set(False)
        o.hide_viewport = False
        m = o.modifiers.new("c", "COLLISION")
        o.collision.thickness_outer = 0.003
        o.collision.cloth_friction = 60
        o.collision.damping = 0.5
    bm = []
    F = []
    UV = []
    for i in range(NX + 1):
        for j in range(NZ + 1):
            u, v = i / NX, j / NZ
            x = -0.36 + 0.0 * u + u * 0.92
            z = 4.08 + (v - 0.5) * 0.47  # gathered to 40 cm: the surplus stands up in soft pleats
            w = v * 2 * math.pi
            h = (
                0.034 * math.sin(w * 4 + 1.2 * math.sin(u * 2.1) + 0.7)
                + 0.012 * math.sin(w * 7.3 - u * 2.6)
                + 0.006 * noise.noise(Vector((u * 6, v * 6, 2)))
            )
            x += 0.02 * math.sin(v * 3.1 + 0.4) + 0.008 * noise.noise(Vector((v * 9, 1, 5)))
            bm.append(P(x, 0.80 + h + 0.03 * u, z))
            UV.append((u * LEN, v * WID))
    for i in range(NX):
        for j in range(NZ):
            a = i * (NZ + 1) + j
            F.append((a, a + 1, a + NZ + 2, a + NZ + 1))
    me = bpy.data.meshes.new("throw")
    me.from_pydata([tuple(p) for p in bm], [], F)
    o = bpy.data.objects.new("throw", me)
    s.collection.objects.link(o)
    # rest lengths come from a flat sheet of the true size, not from the gathered start
    k = o.shape_key_add(name="Basis")
    r = o.shape_key_add(name="rest")
    for q, (a, b) in zip(r.data, UV):
        q.co = (a, -b, 0)
    r.value = 0
    o.active_shape_key_index = 0
    o.show_only_shape_key = False
    o.use_shape_key_edit_mode = False
    c = o.modifiers.new("cloth", "CLOTH")
    st = c.settings
    st.rest_shape_key = r
    st.quality = 7
    st.mass = 0.22
    st.air_damping = 1.0
    st.tension_stiffness = 18
    st.compression_stiffness = 12
    st.shear_stiffness = 6
    st.bending_stiffness = 0.35
    st.tension_damping = 8
    st.bending_damping = 0.6
    cs = c.collision_settings
    cs.collision_quality = 3
    cs.distance_min = 0.003
    cs.use_self_collision = True
    cs.self_distance_min = 0.003
    cs.self_friction = 8
    cs.friction = 60
    c.point_cache.frame_start = 1
    c.point_cache.frame_end = int(sys.argv[3]) if len(sys.argv) > 3 else 70
    s.frame_start = 1
    s.frame_end = c.point_cache.frame_end
    import time

    t = time.time()
    for f in range(1, s.frame_end + 1):
        s.frame_set(f)
        if f % 10 == 0:
            e = o.evaluated_get(bpy.context.evaluated_depsgraph_get())
            q = np.empty(len(me.vertices) * 3, np.float32)
            e.data.vertices.foreach_get("co", q)
            q = q.reshape(-1, 3)
            print(f, round(time.time() - t), "s", q.min(0).round(2), q.max(0).round(2), flush=True)
            np.savez_compressed(out, co=q, faces=np.array(F), uv=np.array(UV, np.float32))


main(sys.argv[1], sys.argv[2])
