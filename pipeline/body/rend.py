"""Small Cycles harness. All geometry given in the runtime frame."""

from common import *
import bpy, mathutils

b_ = lambda p: np.stack([p[..., 0], -p[..., 2], p[..., 1]], -1)


def reset(w=900, h=700, spp=48, sky=1.0, sun=3.0, sundir=(-0.5, 0.9, -0.6), bg=(0.55, 0.65, 0.8)):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = spp
    sc.cycles.use_denoising = True
    sc.render.threads_mode = "FIXED"
    sc.render.threads = 2
    sc.render.resolution_x = w
    sc.render.resolution_y = h
    sc.view_settings.view_transform = "AgX"
    sc.cycles.max_bounces = 5
    wd = bpy.data.worlds.new("w")
    sc.world = wd
    wd.use_nodes = True
    wd.node_tree.nodes["Background"].inputs[0].default_value = (*bg, 1)
    wd.node_tree.nodes["Background"].inputs[1].default_value = sky
    l = bpy.data.lights.new("s", "SUN")
    l.energy = sun
    l.angle = 0.02
    l.color = (1, 0.93, 0.82)
    o = bpy.data.objects.new("s", l)
    sc.collection.objects.link(o)
    d = mathutils.Vector(b_(np.array(sundir, float)))
    o.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
    return sc


def mat(
    name,
    col=(0.6, 0.6, 0.6),
    rough=0.5,
    metal=0,
    albedo=None,
    normal=None,
    orm=None,
    sss=0,
    sssr=(0.012, 0.004, 0.002),
    trans=0,
    ior=1.45,
    alpha=False,
    nstr=1,
    scale=None,
):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    t = m.node_tree
    p = t.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = (*col, 1)
    p.inputs["Roughness"].default_value = rough
    p.inputs["Metallic"].default_value = metal
    p.inputs["IOR"].default_value = ior
    p.inputs["Transmission Weight"].default_value = trans
    if sss:
        p.inputs["Subsurface Weight"].default_value = sss
        p.inputs["Subsurface Radius"].default_value = sssr
        p.inputs["Subsurface Scale"].default_value = 1

    def img(path, cs):
        n = t.nodes.new("ShaderNodeTexImage")
        n.image = bpy.data.images.load(path)
        n.image.colorspace_settings.name = cs
        if scale:
            u = t.nodes.new("ShaderNodeUVMap")
            mp = t.nodes.new("ShaderNodeMapping")
            mp.inputs["Scale"].default_value = (scale, scale, 1)
            t.links.new(u.outputs[0], mp.inputs[0])
            t.links.new(mp.outputs[0], n.inputs[0])
        return n

    if albedo:
        i = img(albedo, "sRGB")
        t.links.new(i.outputs[0], p.inputs["Base Color"])
        if alpha:
            t.links.new(i.outputs[1], p.inputs["Alpha"])
    if normal:
        i = img(normal, "Non-Color")
        n = t.nodes.new("ShaderNodeNormalMap")
        n.inputs[0].default_value = nstr
        t.links.new(i.outputs[0], n.inputs[1])
        t.links.new(n.outputs[0], p.inputs["Normal"])
    if orm:
        i = img(orm, "Non-Color")
        s = t.nodes.new("ShaderNodeSeparateColor")
        t.links.new(i.outputs[0], s.inputs[0])
        t.links.new(s.outputs[1], p.inputs["Roughness"])
    return m


def mesh(P, F, m=None, uv=None, N=None, smooth=True, name="m"):
    """F (n,3) or list of polys; uv per-vertex (runtime v down->flipped here is NOT done: v up)"""
    me = bpy.data.meshes.new(name)
    me.from_pydata(b_(np.asarray(P)).tolist(), [], [list(map(int, f)) for f in F])
    if uv is not None:
        l = me.uv_layers.new(name="UVMap")
        vi = np.zeros(len(me.loops), int)
        me.loops.foreach_get("vertex_index", vi)
        l.data.foreach_set("uv", np.asarray(uv)[vi].astype("f4").ravel())
    me.polygons.foreach_set("use_smooth", [smooth] * len(me.polygons))
    if N is not None:
        me.normals_split_custom_set_from_vertices(b_(np.asarray(N)).tolist())
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    if m:
        me.materials.append(m)
    return o


def cam(eye, look, fov=50, up=(0, 1, 0)):
    c = bpy.data.cameras.new("c")
    c.angle = np.radians(fov)
    c.clip_start = 0.01
    o = bpy.data.objects.new("c", c)
    bpy.context.scene.collection.objects.link(o)
    e, l, u = [b_(np.array(x, float)) for x in (eye, look, up)]
    f = (l - e) / np.linalg.norm(l - e)
    r = np.cross(f, u)
    r /= np.linalg.norm(r)
    u = np.cross(r, f)
    M = np.eye(4)
    M[:3, 0] = r
    M[:3, 1] = u
    M[:3, 2] = -f
    M[:3, 3] = e
    o.matrix_world = mathutils.Matrix(M.tolist())
    bpy.context.scene.camera = o


def shoot(path):
    s = bpy.context.scene
    s.render.image_settings.file_format = "JPEG"
    s.render.image_settings.quality = 88
    s.render.filepath = path
    bpy.ops.render.render(write_still=True)
