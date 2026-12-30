"""Cycles shading, sun and sky, camera helpers. Shared by previews, bakes and ground-truth renders."""

import os

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
import sys
from geo import *
from materials import MATS, FLAT
import os

T = ROOT + "/build/tex/"
SUN = Vector((-0.40777, 0.57424, -0.70991))  # runtime direction to the sun, from the NOAA equations
SUN_E = (22.0, 18.6, 14.6)
SKY_K = 0.18
SKY_TINT = (1.32, 1.0, 0.80)  # sky diffuse horizontal about 0.2 of the sun's, measured with a white plane


def shade():
    for m in list(bpy.data.materials):
        k = m.name
        if not (k in MATS or k in FLAT or k in ("glass", "coffee", "leaf", "twig", "grass")):
            continue
        m.use_nodes = True
        nt = m.node_tree
        N = nt.nodes
        L = nt.links
        N.clear()
        out = N.new("ShaderNodeOutputMaterial")
        b = N.new("ShaderNodeBsdfPrincipled")
        L.new(b.outputs[0], out.inputs[0])
        m.diffuse_color = (0.8, 0.8, 0.8, 1)
        if k == "glass":
            N.clear()
            out = N.new("ShaderNodeOutputMaterial")
            mix = N.new("ShaderNodeMixShader")
            tr = N.new("ShaderNodeBsdfTransparent")
            gl = N.new("ShaderNodeBsdfGlossy")
            fr = N.new("ShaderNodeFresnel")
            fr.inputs[0].default_value = 1.45
            tr.inputs[0].default_value = (0.955, 0.972, 0.962, 1)
            gl.inputs["Roughness"].default_value = 0.0
            geo_ = N.new("ShaderNodeNewGeometry")
            inv = N.new("ShaderNodeMath")
            inv.operation = "SUBTRACT"
            inv.inputs[0].default_value = 1
            L.new(geo_.outputs["Backfacing"], inv.inputs[1])
            mm = N.new("ShaderNodeMath")
            mm.operation = "MULTIPLY"
            L.new(inv.outputs[0], mm.inputs[0])
            L.new(fr.outputs[0], mm.inputs[1])
            L.new(mm.outputs[0], mix.inputs[0])
            L.new(tr.outputs[0], mix.inputs[1])
            L.new(gl.outputs[0], mix.inputs[2])
            L.new(mix.outputs[0], out.inputs[0])
            continue
        if k == "coffee":
            b.inputs["Base Color"].default_value = (0.016, 0.007, 0.003, 1)
            b.inputs["Roughness"].default_value = 0.08
            continue
        tint = N.new("ShaderNodeVertexColor")
        tint.layer_name = "tint"
        mul = N.new("ShaderNodeMix")
        mul.data_type = "RGBA"
        mul.blend_type = "MULTIPLY"
        mul.inputs[0].default_value = 1
        L.new(tint.outputs[0], mul.inputs[7])
        L.new(mul.outputs[2], b.inputs["Base Color"])
        if k in FLAT:
            c, r, me = FLAT[k]
            mul.inputs[6].default_value = (*c, 1)
            b.inputs["Roughness"].default_value = r
            b.inputs["Metallic"].default_value = me
        elif k in MATS:
            s = MATS[k]
            uv = N.new("ShaderNodeUVMap")
            uv.uv_map = "UVMap"
            mp = N.new("ShaderNodeMapping")
            sc = 1 / s["m"]
            mp.inputs["Scale"].default_value = (sc, sc, 1)
            L.new(uv.outputs[0], mp.inputs[0])
            a = N.new("ShaderNodeTexImage")
            a.image = bpy.data.images.load(T + k + "_a.png", check_existing=True)
            n = N.new("ShaderNodeTexImage")
            n.image = bpy.data.images.load(T + k + "_n.png", check_existing=True)
            n.image.colorspace_settings.name = "Non-Color"
            L.new(mp.outputs[0], a.inputs[0])
            L.new(mp.outputs[0], n.inputs[0])
            L.new(a.outputs[0], mul.inputs[6])
            sep = N.new("ShaderNodeSeparateColor")
            L.new(n.outputs[0], sep.inputs[0])
            L.new(sep.outputs[2], b.inputs["Roughness"])
            cb = N.new("ShaderNodeCombineColor")
            L.new(sep.outputs[0], cb.inputs[0])
            L.new(sep.outputs[1], cb.inputs[1])
            cb.inputs[2].default_value = 0.98
            nm = N.new("ShaderNodeNormalMap")
            L.new(cb.outputs[0], nm.inputs[1])
            L.new(nm.outputs[0], b.inputs["Normal"])
            if k.startswith("linen"):
                b.inputs["Sheen Weight"].default_value = 0.25
        else:  # leaves: vertex colour, thin translucency
            mul.inputs[6].default_value = (1, 1, 1, 1)
            b.inputs["Roughness"].default_value = 0.42 if k == "leaf" else 0.75
            if k != "twig":
                tr = N.new("ShaderNodeBsdfTranslucent")
                mx = N.new("ShaderNodeMixShader")
                mx.inputs[0].default_value = 0.30 if k == "leaf" else 0.38
                hs = N.new("ShaderNodeMix")
                hs.data_type = "RGBA"
                hs.blend_type = "MULTIPLY"
                hs.inputs[0].default_value = 1
                hs.inputs[7].default_value = (1.5, 1.7, 0.55, 1)
                L.new(mul.outputs[2], hs.inputs[6])
                L.new(hs.outputs[2], tr.inputs[0])
                L.new(b.outputs[0], mx.inputs[1])
                L.new(tr.outputs[0], mx.inputs[2])
                L.new(mx.outputs[0], out.inputs[0])


def lights(sun=True, sky=True):
    s = bpy.context.scene
    if sun:
        l = bpy.data.lights.new("sun", "SUN")
        l.energy = 1
        l.color = SUN_E
        l.angle = math.radians(0.53)
        o = bpy.data.objects.new("sun", l)
        s.collection.objects.link(o)
        d = P(*SUN)
        o.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
    w = bpy.data.worlds.new("w")
    s.world = w
    w.use_nodes = True
    nt = w.node_tree
    bg = nt.nodes.get("Background") or nt.nodes.new("ShaderNodeBackground")
    if sky:
        t = nt.nodes.new("ShaderNodeTexSky")
        t.sky_type = (
            "MULTIPLE_SCATTERING"
            if "MULTIPLE_SCATTERING" in [i.identifier for i in t.bl_rna.properties["sky_type"].enum_items]
            else t.sky_type
        )
        t.sun_disc = False
        t.sun_elevation = math.radians(35.05)
        d = P(*SUN)
        t.sun_rotation = math.atan2(d.x, d.y)
        for a, v in (
            ("air_density", 1.0),
            ("aerosol_density", 0.7),
            ("dust_density", 0.7),
            ("ozone_density", 1.0),
            ("altitude", 10),
        ):
            if hasattr(t, a):
                setattr(t, a, v)
        mu = nt.nodes.new("ShaderNodeMix")
        mu.data_type = "RGBA"
        mu.blend_type = "MULTIPLY"
        mu.inputs[0].default_value = 1
        mu.inputs[7].default_value = (*SKY_TINT, 1)
        nt.links.new(t.outputs[0], mu.inputs[6])
        nt.links.new(mu.outputs[2], bg.inputs[0])
        bg.inputs[1].default_value = SKY_K
    else:
        bg.inputs[0].default_value = (0, 0, 0, 1)


def gpu(c):
    """GPU=OPTIX, CUDA, HIP, ONEAPI or METAL in the environment moves the tracing to the graphics card."""
    k = os.environ.get("GPU")
    if not k:
        return
    p = bpy.context.preferences.addons["cycles"].preferences
    p.compute_device_type = k
    p.get_devices()
    for d in p.devices:
        d.use = d.type == k
    c.device = "GPU"


def setup(w=960, h=540, spp=64, threads=4, exp=0):
    s = bpy.context.scene
    s.render.engine = "CYCLES"
    c = s.cycles
    gpu(c)
    c.samples = spp
    c.use_denoising = True
    c.use_adaptive_sampling = True
    c.adaptive_threshold = 0.03
    c.max_bounces = 10
    c.diffuse_bounces = 6
    c.glossy_bounces = 4
    c.transparent_max_bounces = 24
    c.transmission_bounces = 6
    c.sample_clamp_indirect = 12
    c.caustics_reflective = False
    c.caustics_refractive = False
    c.use_guiding = os.environ.get("GUIDE", "1") == "1"
    c.guiding_training_samples = (
        48  # guiding learns where light comes from: a quarter less noise for the same time on a CPU
    )
    s.render.threads_mode = "FIXED"
    s.render.threads = threads
    s.render.resolution_x = w
    s.render.resolution_y = h
    s.render.resolution_percentage = 100
    s.view_settings.view_transform = "AgX"
    s.view_settings.look = "AgX - Base Contrast"
    s.view_settings.exposure = exp
    s.render.use_persistent_data = True


def cam(eye, at, fov=65):
    s = bpy.context.scene
    c = bpy.data.objects.get("cam")
    if not c:
        c = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
        s.collection.objects.link(c)
        s.camera = c
    c.data.sensor_fit = "HORIZONTAL"
    c.data.angle = math.radians(fov)
    c.data.clip_start = 0.01
    c.location = P(*eye)
    c.rotation_euler = (P(*at) - P(*eye)).to_track_quat("-Z", "Y").to_euler()
    return c


def shot(path, png=False):
    s = bpy.context.scene
    s.render.image_settings.file_format = "PNG" if png else "JPEG"
    s.render.image_settings.quality = 92
    s.render.filepath = path
    bpy.ops.render.render(write_still=True)


VIEWS = {
    "throw": ((1.3, 1.2, 3.0), (0.1, 0.45, 4.15), 45, 0.6),
    "trunk": ((-2.2, 1.5, -4.0), (-3.3, 0.95, -5.2), 52, -1.4),
    "sofa2": ((-0.2, 1.3, 2.6), (-0.5, 0.5, 4.4), 60, 0.4),
    "seated": ((-1.45, 1.14, 4.1), (-1.6, 1.05, 0), 72, -0.9),
    "room": ((4.9, 1.62, 0.7), (-3.6, 0.75, 5.2), 74, 0.1),
    "kitchen": ((-3.2, 1.62, 1.2), (3.6, 0.95, 5.6), 66, 0.4),
    "sofa": ((-2.2, 1.35, 2.2), (-0.8, 0.5, 4.5), 52, 0.2),
    "table": ((-1.35, 0.95, 3.75), (-0.95, 0.36, 2.95), 52, 0.2),
    "facade": ((1.8, 1.62, -8.2), (-0.6, 1.2, 0), 70, -1.4),
    "tree": ((1.2, 1.62, -1.2), (-3.3, 2.3, -5.2), 62, -1.4),
    "doorway": ((-1.6, 1.65, 0.0), (-2.4, 1.3, -4.4), 75, -1.2),
    "back": ((-3.6, 1.65, -3.6), (1.5, 1.2, 3.0), 70, -1.2),
    "lawn": ((-0.6, 1.62, -4.2), (-0.2, 0, -5.6), 60, -1.4),
    "up": ((-2.0, 1.65, -3.9), (-3.2, 4.2, -5.4), 75, -1.2),
    "bark": ((-2.5, 1.4, -4.4), (-3.3, 0.9, -5.2), 45, -1.2),
    "art": ((-3.4, 1.6, 3.75), (-5.4, 1.6, 3.75), 50, 0.2),
    "mags": ((-1.3, 0.85, 3.3), (-1.3, 0.36, 2.93), 50, 0),
    "plants": ((-3.6, 1.4, -7), (-6.4, 0.5, -6.2), 60, -1.2),
    "pergola": ((2.2, 1.6, -4.6), (5.3, 1.1, -1.4), 62, -1.2),
}
if __name__ == "__main__":
    f = sys.argv[1]
    names = sys.argv[2].split(",")
    spp = int(sys.argv[3]) if len(sys.argv) > 3 else 48
    w = int(sys.argv[4]) if len(sys.argv) > 4 else 800
    bpy.ops.wm.open_mainfile(filepath=(ROOT + "/build/") + f)
    for o in list(bpy.context.scene.collection.objects):
        bpy.data.objects.remove(o)
    shade()
    lights()
    setup(w, int(w * 9 / 16), spp)
    if bpy.data.collections.get("mug"):
        for o in bpy.data.collections["mug"].objects:
            o.matrix_world = Matrix.Translation(P(-0.62, 0.36, 3.12)) @ o.matrix_world
    import time

    for n in names:
        e, a, fv, ex = VIEWS[n]
        cam(e, a, fv)
        bpy.context.scene.view_settings.exposure = ex
        t = time.time()
        shot(f"/tmp/v_{n}.jpg")
        print(n, round(time.time() - t, 1), flush=True)
