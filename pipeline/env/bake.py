"""Bakes for the real-time renderer. Stages: prep | lm <atlas> | verts | probes | refl <i> | sky. Sun light that arrives directly is
never baked: the renderer adds it with shadow maps, so moving leaves, the door and the player shade every surface once.
"""

import os

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
import sys, time, json, random
from look import *
import numpy as np
import scipy.ndimage as nd

B = ROOT + "/build/"
OUT = B + "bake/"
os.makedirs(OUT, exist_ok=True)
s = None
ATLAS = {"interior": 2048, "exterior": 2048, "lawn": 1024}


def clean():
    for o in list(bpy.context.scene.collection.objects):
        bpy.data.objects.remove(o)


def join(obs, name):
    bpy.ops.object.select_all(action="DESELECT")
    for o in obs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = obs[0]
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    bpy.ops.object.join()
    o = bpy.context.view_layer.objects.active
    o.name = name
    return o


def dense(o):
    me = o.data
    n = len(me.vertices)
    if o.name.startswith(("arm_", "sofa_back", "dr_book", "seat", "back", "throw", "drape", "fringe")):
        return True
    if n < 200 or o.name.startswith(("rug", "art")):
        return False
    e = np.empty(len(me.edges) * 2, np.int32)
    me.edges.foreach_get("vertices", e)
    c = np.empty(n * 3, np.float32)
    me.vertices.foreach_get("co", c)
    c = c.reshape(-1, 3)
    s = np.abs(np.array(o.matrix_world.to_scale())).max()
    l = np.linalg.norm(c[e[::2]] - c[e[1::2]], axis=1) * s
    return np.percentile(l, 90) < 0.035


def prep():
    bpy.ops.wm.open_mainfile(filepath=B + "env.blend")
    clean()
    sc = bpy.context.scene
    for me in {o.data for o in bpy.data.objects if o.type == "MESH"}:
        if me.uv_layers:
            me.uv_layers[0].name = "UVMap"
        for l in list(me.uv_layers)[1:]:
            me.uv_layers.remove(l)
        for a in list(me.color_attributes):
            if a.name not in ("tint", "wind"):
                me.color_attributes.remove(a)
    for o in [
        o for o in bpy.data.objects if o.name.startswith("dr_towel") and o.modifiers
    ]:  # joining would drop the cloth's thickness
        me = bpy.data.meshes.new_from_object(o.evaluated_get(bpy.context.evaluated_depsgraph_get()))
        o.modifiers.clear()
        o.data = me
    pots = [o for o in bpy.data.objects if o.name.startswith("plant_a")]
    for o in pots:
        o["lm"] = False
    soft = [
        o for o in bpy.data.collections["interior"].objects if o.type == "MESH" and o.get("lm") and dense(o)
    ]  # curved, finely meshed things carry their light per vertex; the atlas is kept for flat surfaces
    for o in soft:
        o["lm"] = False
    print("soft", len(soft), sorted({o.name.split(".")[0] for o in soft}))
    join(soft, "V_soft")
    for a, src in (("interior", "interior"), ("exterior", "exterior")):
        obs = [
            o
            for o in bpy.data.collections[src].objects
            if o.type == "MESH" and o.get("lm") and o.name != "lawn_ground"
        ]
        t = time.time()
        o = join(obs, "LM_" + a)
        me = o.data
        me.uv_layers.new(name="LM")
        me.uv_layers.active = me.uv_layers["LM"]
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.smart_project(
            angle_limit=math.radians(60),
            island_margin=0,
            area_weight=0,
            correct_aspect=False,
            scale_to_bounds=False,
        )
        bpy.ops.uv.select_all(action="SELECT")
        bpy.ops.uv.average_islands_scale()
        bpy.ops.uv.pack_islands(
            margin_method="FRACTION", margin=1.6 / ATLAS[a], rotate=True, shape_method="AABB"
        )
        bpy.ops.object.mode_set(mode="OBJECT")
        uv = np.empty(len(me.loops) * 2, np.float32)
        me.uv_layers["LM"].data.foreach_get("uv", uv)
        print(
            a,
            "objects",
            len(obs),
            "tris~",
            len(me.polygons),
            "uv",
            uv.min().round(3),
            uv.max().round(3),
            round(time.time() - t, 1),
            "s",
            flush=True,
        )
    o = bpy.data.objects["lawn_ground"]
    o.name = "LM_lawn"
    me = o.data
    l = me.uv_layers.new(name="LM")
    co = np.array([me.vertices[x.vertex_index].co[:2] for x in me.loops], np.float32)
    u = np.c_[(co[:, 0] + 7) / 14, (co[:, 1] - 3) / 7.25]
    l.data.foreach_set("uv", u.astype(np.float32).ravel())
    obs = [o for o in bpy.data.collections["plants"].objects if o.type == "MESH"]
    v = join(obs, "V_plants")
    join(pots, "V_pot")
    bpy.data.objects["olive_wood"].name = "V_olive_wood"
    bpy.data.objects["olive_leaves"].name = "V_olive_leaves"
    bpy.data.objects["fallen"].name = "V_fallen"
    bpy.ops.wm.save_as_mainfile(filepath=B + "prep.blend", compress=False)
    orient()


def openp(threads=4, spp=64):
    bpy.ops.wm.open_mainfile(filepath=B + "prep.blend")
    clean()
    shade()
    setup(64, 64, spp, threads)
    return bpy.context.scene


def solo(o):
    bpy.ops.object.select_all(action="DESELECT")
    o.select_set(True)
    bpy.context.view_layer.objects.active = o


def relight(sun, sky):
    for x in list(bpy.data.lights):
        bpy.data.lights.remove(x)
    lights(sun, sky)


UPSIDE = {
    "rug": (2, 1),
    "mags": (2, 1),
    "art": (0, 1),
}  # single-sheet meshes and the Blender axis their front must face


def orient():
    import bmesh

    o = bpy.data.objects["LM_interior"]
    me = o.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.faces.ensure_lookup_table()
    fl = []
    for f in bm.faces:
        a = UPSIDE.get(me.materials[f.material_index].name)
        if a and f.normal[a[0]] * a[1] < -0.2:
            fl.append(f)
    if fl:
        bmesh.ops.reverse_faces(bm, faces=fl)
        bm.to_mesh(me)
        bpy.ops.wm.save_mainfile(compress=False)
    print("turned", len(fl), "faces")
    bm.free()


def patch(a, names, spp):  # re-bake some materials of an atlas and merge them into the saved maps
    openp(3, spp)
    o = bpy.data.objects["LM_" + a]
    solo(o)
    me = o.data
    ids = [i for i, m in enumerate(me.materials) if m.name in names]
    bpy.ops.object.mode_set(mode="OBJECT")
    for p in me.polygons:
        p.select = p.material_index in ids
    bpy.context.tool_settings.mesh_select_mode = (False, False, True)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.separate(type="SELECTED")
    bpy.ops.object.mode_set(mode="OBJECT")
    n = [x for x in bpy.context.selected_objects if x != o][0]
    me = n.data
    me.uv_layers["LM"].active = True
    me.uv_layers.active = me.uv_layers["LM"]
    res = ATLAS[a]
    for p, sun, sky, fl in PASSES:
        relight(sun, sky)
        im = bpy.data.images.new("p_" + p, res, res, alpha=True, float_buffer=True)
        im.colorspace_settings.name = "Non-Color"
        for m in me.materials:
            k = m.node_tree.nodes.new("ShaderNodeTexImage")
            k.image = im
            [setattr(q, "select", False) for q in m.node_tree.nodes]
            k.select = True
            m.node_tree.nodes.active = k
        solo(n)
        bpy.ops.object.bake(type="DIFFUSE", pass_filter=fl, margin=6, margin_type="EXTEND", use_clear=True)
        px = np.empty(res * res * 4, np.float32)
        im.pixels.foreach_get(px)
        px = px.reshape(res, res, 4)
        f = OUT + f"lm_{a}_{p}.npy"
        b = np.load(f)
        k = px[..., :3].sum(-1) > 0
        b[k] = px[k]
        np.save(f, b)
        print("patched", a, p, int(k.sum()), "texels mean", px[k][:, :3].mean(0).round(3), flush=True)


PASSES = (("sky", False, True, {"DIRECT", "INDIRECT"}), ("sun", True, False, {"INDIRECT"}))


def lm(a, spp):
    openp(3, spp)
    bpy.context.scene.cycles.use_adaptive_sampling = False
    o = bpy.data.objects["LM_" + a]
    me = o.data
    me.uv_layers["LM"].active = True
    me.uv_layers.active = me.uv_layers["LM"]
    res = ATLAS[a]
    for p, sun, sky, fl in PASSES:
        t = time.time()
        relight(sun, sky)
        im = bpy.data.images.new("lm_" + p, res, res, alpha=True, float_buffer=True)
        im.colorspace_settings.name = "Non-Color"
        for m in me.materials:
            m.use_nodes = True
            n = m.node_tree.nodes.new("ShaderNodeTexImage")
            n.image = im
            [setattr(q, "select", False) for q in m.node_tree.nodes]
            n.select = True
            m.node_tree.nodes.active = n
        solo(o)
        bpy.ops.object.bake(type="DIFFUSE", pass_filter=fl, margin=6, margin_type="EXTEND", use_clear=True)
        px = np.empty(res * res * 4, np.float32)
        im.pixels.foreach_get(px)
        np.save(OUT + f"lm_{a}_{p}.npy", px.reshape(res, res, 4).astype(np.float32))
        print(
            "lm",
            a,
            p,
            round(time.time() - t),
            "s mean",
            px.reshape(-1, 4)[:, :3].mean(0).round(3),
            flush=True,
        )


def verts(spp, names=None):
    openp(3, spp)
    bpy.context.scene.cycles.use_adaptive_sampling = (
        False  # a vertex has no neighbours to judge noise by, so adaptive sampling stops far too early
    )
    for n in names or ("V_soft", "V_olive_leaves", "V_olive_wood", "V_plants", "V_pot", "V_fallen"):
        o = bpy.data.objects[n]
        me = o.data
        for p, sun, sky, fl in PASSES:
            t = time.time()
            relight(sun, sky)
            a = me.color_attributes.new("b", "FLOAT_COLOR", "POINT")
            me.color_attributes.active_color = a
            bpy.context.scene.render.bake.target = "VERTEX_COLORS"
            solo(o)
            bpy.ops.object.bake(type="DIFFUSE", pass_filter=fl, target="VERTEX_COLORS", use_clear=True)
            c = np.empty(len(me.vertices) * 4, np.float32)
            me.color_attributes["b"].data.foreach_get("color", c)
            np.save(OUT + f"v_{n}_{p}.npy", c.reshape(-1, 4)[:, :3])
            me.color_attributes.remove(me.color_attributes["b"])
            print(n, p, round(time.time() - t), "s", c.reshape(-1, 4)[:, :3].mean(0).round(3), flush=True)


def pano(at, w, h, spp, path, den=True):
    s = bpy.context.scene
    c = bpy.data.objects.get("pc")
    if not c:
        d = bpy.data.cameras.new("pc")
        c = bpy.data.objects.new("pc", d)
        s.collection.objects.link(c)
        d.type = "PANO"
        (d if hasattr(d, "panorama_type") else d.cycles).panorama_type = "EQUIRECTANGULAR"
        d.clip_start = 0.02
    s.camera = c
    c.location = P(*at)
    c.rotation_euler = (math.pi / 2, 0, 0)
    s.render.resolution_x = w
    s.render.resolution_y = h
    s.cycles.samples = spp
    s.cycles.use_denoising = den
    s.render.image_settings.file_format = "OPEN_EXR"
    s.render.filepath = path
    bpy.ops.render.render(write_still=True)
    im = bpy.data.images.load(path, check_existing=False)
    px = np.empty(w * h * 4, np.float32)
    im.pixels.foreach_get(px)
    bpy.data.images.remove(im)
    return px.reshape(h, w, 4)[:, :, :3][::-1]  # row 0 = zenith, centre column = garden (-z)


GRID = {
    "in": ((-5.0, 0.35, 0.5), (1.667, 1.05, 1.5), (7, 3, 5)),
    "out": ((-6.2, 0.3, -9.6), (1.7714, 1.15, 1.3143), (8, 3, 8)),
}


def probes(only=None):
    openp(3, 48)
    lights()
    r = {}
    for k, (o, d, n) in GRID.items():
        if only and k != only:
            continue
        t = time.time()
        L = []
        for y in range(n[1]):
            for z in range(n[2]):
                for x in range(n[0]):
                    L.append(
                        pano(
                            (o[0] + x * d[0], o[1] + y * d[1], o[2] + z * d[2]),
                            32,
                            16,
                            48,
                            "/tmp/pr.exr",
                            False,
                        )
                    )
        np.save(OUT + f"probe_{k}.npy", np.array(L))
        print("probes", k, len(L), round(time.time() - t), "s", flush=True)


REFL = [(-1.2, 1.35, 3.2), (3.2, 1.5, 3.0), (-0.6, 1.5, -1.9), (0.8, 1.5, -6.2)]


def far(me, s):
    """The tree line behind the seven single trees: clusters of three, shared by the backdrop cards and the glass reflections."""
    r_ = random.Random(12)
    G = []
    # far enough back that their shadows, which the house bake does not contain, would end at the fence
    for i, (x, z, k) in enumerate(
        (
            (-21, -19, 0.62),
            (-13, -23, 0.66),
            (-6, -25, 0.60),
            (1, -24, 0.64),
            (8, -25, 0.60),
            (15, -22, 0.66),
            (22, -17, 0.60),
        )
    ):
        g = []
        for q in range(3):
            o = bpy.data.objects.new(f"far{i}_{q}", me)
            s.collection.objects.link(o)
            o.matrix_world = (
                Matrix.Translation(
                    P(x + (q - 1) * 2.6 + r_.uniform(-0.8, 0.8), -0.4, z + r_.uniform(-1.2, 1.2))
                )
                @ Matrix.Rotation(r_.uniform(0, 6.28), 4, "Z")
                @ Matrix.Scale(k * r_.uniform(0.72, 1.05), 4)
            )
            g.append(o)
        G.append(g)
    return G


def refl(only=None):
    openp(3, 96)
    lights()
    d = [o for o in bpy.data.objects if o.name.startswith("dist")][0]
    for o in [o for g in far(d.data, bpy.context.scene) for o in g]:
        o.visible_shadow = False
        o.visible_diffuse = False  # seen in the panorama, but casting nothing onto the baked garden
    for i, p in enumerate(REFL):
        if only is not None and i != only:
            continue
        t = time.time()
        np.save(
            OUT + f"refl_{i}.npy",
            pano(
                p,
                *((4096, 2048, 32) if i == 2 else (2048, 1024, 48) if i > 1 else (768, 384, 96)),
                f"/tmp/rf{i}.exr",
            ),
        )
        print("refl", i, round(time.time() - t), "s", flush=True)


def sky():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    setup(64, 64, 4, 2)
    lights(False, True)
    np.save(OUT + "sky.npy", pano((0, 1.6, 0), 2048, 1024, 1, "/tmp/sky.exr", False))
    print("sky done")


def distant():
    """Backdrop trees as radiance cards seen from the garden: tight frames, seven single trees in front and clusters of three behind them."""
    openp(2, 40)
    lights()
    s = bpy.context.scene
    s.render.film_transparent = True
    eye = (0, 1.6, -3.6)
    R_ = []
    N = 768
    D = [o for o in bpy.data.objects if o.name.startswith("dist")]
    for o in bpy.data.objects:
        if o.type == "MESH" and o not in D:
            o.hide_render = True
    me = D[0].data
    G = [[o] for o in D]
    G += far(me, s)
    co = np.empty(len(me.vertices) * 3, np.float32)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    bpy.context.view_layer.update()
    A = [o for g in G for o in g]
    E = np.array(P(*eye))
    s.cycles.samples = 40
    s.cycles.use_denoising = False
    s.cycles.transparent_max_bounces = 64
    s.render.image_settings.file_format = "OPEN_EXR"
    s.render.image_settings.color_mode = "RGBA"
    for i, g in enumerate(G):
        for q in A:
            q.hide_render = q not in g
        W = (
            np.concatenate(
                [co @ np.array(o.matrix_world)[:3, :3].T + np.array(o.matrix_world)[:3, 3] for o in g]
            )
            - E
        )
        ctr = (W.min(0) + W.max(0)) / 2
        f = ctr / np.linalg.norm(ctr)
        r = np.cross(f, (0, 0, 1))
        r /= np.linalg.norm(r)
        u = np.cross(r, f)
        dist = float(np.median(W @ f))
        X = W @ r / (W @ f)
        Y = W @ u / (W @ f)
        x0, x1, y0, y1 = X.min() * 1.005, X.max() * 1.005, Y.min(), Y.max() * 1.005
        big = max(x1 - x0, y1 - y0)
        w, h = round(N * (x1 - x0) / big), round(N * (y1 - y0) / big)
        s.render.resolution_x, s.render.resolution_y = w, h
        k = cam(eye, (0, 0, -10))
        k.rotation_euler = Vector(f).to_track_quat("-Z", "Y").to_euler()
        d = k.data
        d.sensor_fit = "AUTO"
        d.angle = 2 * math.atan(big / 2)
        d.shift_x = (x0 + x1) / 2 / big
        d.shift_y = (y0 + y1) / 2 / big
        p = f"/tmp/di{i}.exr"
        s.render.filepath = p
        bpy.ops.render.render(write_still=True)
        im = bpy.data.images.load(p, check_existing=False)
        px = np.empty(w * h * 4, np.float32)
        im.pixels.foreach_get(px)
        px = nd.zoom(px.reshape(h, w, 4)[::-1], (N / h, N / w, 1), order=1, grid_mode=True, mode="nearest")
        np.save(OUT + f"dist_{i}.npy", px.astype(np.float16))
        C = [E + (f + r * a + u * b) * dist for a, b in ((x0, y1), (x1, y1), (x1, y0), (x0, y0))]
        R_.append([[float(v[0]), float(v[2]), float(-v[1])] for v in C])
        print("dist", i, round(dist, 1), "aspect", f"{w}x{h}", flush=True)
    json.dump(R_, open(OUT + "dist.json", "w"))


if __name__ == "__main__":
    a = sys.argv[1]
    {
        "prep": prep,
        "lm": lambda: lm(sys.argv[2], int(sys.argv[3])),
        "verts": lambda: verts(int(sys.argv[2]), sys.argv[3].split(",") if len(sys.argv) > 3 else None),
        "probes": lambda: probes(sys.argv[2] if len(sys.argv) > 2 else None),
        "refl": lambda: refl(int(sys.argv[2]) if len(sys.argv) > 2 else None),
        "sky": sky,
        "distant": distant,
        "orient": lambda: (bpy.ops.wm.open_mainfile(filepath=B + "prep.blend"), orient()),
        "patch": lambda: patch(sys.argv[2], sys.argv[3].split(","), int(sys.argv[4])),
    }[a]()
