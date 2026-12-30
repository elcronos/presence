import os

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
"""layers.py out t,... width spp [x0,x1,y0,y1] : what lies under a finished picture, from the same camera and the same scene.
out_t_materials.png  the surfaces' own colours under a plain lamp at the eye, no sun, no sky
out_t_solid.png      the same shapes in one grey
out_t_mesh.png       the triangles the computer actually works with"""
import sys

sys.path[:0] = [ROOT + "/pipeline/env", ROOT + "/gs/data"]
a = sys.argv[1:]
from look import *
import photo, json, exr
from PIL import Image

bpy.ops.wm.open_mainfile(filepath=ROOT + "/build/env.blend")
for o in list(bpy.context.scene.collection.objects):
    bpy.data.objects.remove(o)
shade()
lights()
photo.improve()
W = int(a[2])
setup(W, W * 9 // 16, int(a[3]))
s = bpy.context.scene
vl = s.view_layers[0]
r = s.render
for o in bpy.data.collections["mug"].objects:
    o.matrix_world = Matrix.Translation(P(-0.62, 0.36, 3.12)) @ o.matrix_world
for o in photo.panes():
    o.hide_render = True  # glass has no colour of its own
for k in ("diffuse_color", "glossy_color", "transmission_color", "normal", "z"):
    setattr(vl, "use_pass_" + k, True)
s.cycles.use_denoising = False
s.cycles.max_bounces = 1
s.cycles.transparent_max_bounces = 16
if len(a) > 4:
    r.use_border = True
    r.use_crop_to_border = True
    r.border_min_x, r.border_max_x, r.border_min_y, r.border_max_y = map(float, a[4].split(","))
F = json.load(open(os.environ.get("VIEW", ROOT + "/film/data/view-indoors.json")))["frames"]
c = cam((0, 1, 0), (0, 1, -1), 70)


def shoot(p):
    im = r.image_settings
    if hasattr(im, "media_type"):
        im.media_type = "MULTI_LAYER_IMAGE"
    im.file_format = "OPEN_EXR_MULTILAYER"
    im.color_depth = "32"
    im.exr_codec = "NONE"
    im.use_exr_interleave = True
    r.filepath = p + ".exr"
    bpy.ops.render.render(write_still=True)
    ch = exr.read(p + ".exr")
    os.remove(p + ".exr")
    return lambda e: np.array(next(ch[k] for k in ch if k.endswith(e)))


srgb = lambda v: np.where(v <= 0.0031308, 12.92 * v, 1.055 * np.clip(v, 1e-9, None) ** (1 / 2.4) - 0.055)
save = lambda v, p: Image.fromarray(
    (np.clip(srgb(np.clip(v, 0, 1)), 0, 1) * 255 + 0.5).astype(np.uint8)
).save(p)
mesh = bpy.data.materials.new("mesh_view")
mesh.use_nodes = True
nt = mesh.node_tree
nt.nodes.clear()
N = nt.nodes.new
out = N("ShaderNodeOutputMaterial")
e = N("ShaderNodeEmission")
wf = N("ShaderNodeWireframe")
wf.use_pixel_size = True
wf.inputs[0].default_value = max(0.7, W / 2600)
g = N("ShaderNodeNewGeometry")
d = N("ShaderNodeVectorMath")
d.operation = "DOT_PRODUCT"
nt.links.new(g.outputs["Normal"], d.inputs[0])
nt.links.new(g.outputs["Incoming"], d.inputs[1])
ab = N("ShaderNodeMath")
ab.operation = "ABSOLUTE"
nt.links.new(d.outputs["Value"], ab.inputs[0])
mr = N("ShaderNodeMapRange")
nt.links.new(ab.outputs[0], mr.inputs[0])
mr.inputs[3].default_value = 0.012
mr.inputs[4].default_value = 0.075
mx = N("ShaderNodeMix")
mx.data_type = "FLOAT"
nt.links.new(wf.outputs[0], mx.inputs[0])
nt.links.new(mr.outputs[0], mx.inputs[2])
mx.inputs[3].default_value = 0.62
nt.links.new(mx.outputs[0], e.inputs[0])
nt.links.new(e.outputs[0], out.inputs[0])
BG = np.array([0.030, 0.032, 0.034])
for t in a[1].split(","):
    f = min(F, key=lambda q: abs(q["t"] - float(t)))
    x, y, z, w = f["q"]
    R = np.array(
        [
            [1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)],
            [2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)],
            [2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)],
        ]
    )
    b = lambda v: (v[0], -v[2], v[1])
    X, Y, Z = (b(R[:, i]) for i in range(3))
    o = b(f["eye"])
    c.matrix_world = Matrix([[X[i], Y[i], Z[i], o[i]] for i in range(3)] + [[0, 0, 0, 1]])
    p = f"{a[0]}_{t}"
    vl.material_override = None
    q = shoot(p)
    al = sum(
        np.stack([q(k + "." + n) for n in "RGB"], -1)
        for k in ("Diffuse Color", "Glossy Color", "Transmission Color")
    )
    nrm = np.stack([q("Normal." + n) for n in "XYZ"], -1)
    near = (q("Depth.Z") < 1e5) if True else 0
    H, W_ = near.shape
    x0, x1, y0, y1 = map(float, a[4].split(",")) if len(a) > 4 else (0, 1, 0, 1)
    u = (x0 + (np.arange(W_) + 0.5) / W_ * (x1 - x0) - 0.5) * 2 * math.tan(math.radians(35))
    v = (y1 - (np.arange(H) + 0.5) / H * (y1 - y0) - 0.5) * 2 * math.tan(math.radians(35)) * 9 / 16
    ray = u[None, :, None] * np.array(X) + v[:, None, None] * np.array(Y) - np.array(Z)
    ray /= np.linalg.norm(ray, axis=-1, keepdims=True)
    ln = np.linalg.norm(nrm, axis=-1)
    sh = np.where(ln > 0.05, np.abs((nrm * ray).sum(-1)) / np.maximum(ln, 0.05), 0.5)
    up = nrm[..., 2] / np.maximum(ln, 0.05)
    sh = (0.30 + 0.55 * sh + 0.15 * up)[..., None]
    m = near[..., None]
    save(np.where(m, al * sh * 1.15, BG), p + "_materials.png")
    save(np.where(m, 0.46 * sh**1.6, BG), p + "_solid.png")
    vl.material_override = mesh
    q = shoot(p)
    em = np.stack([q("Combined." + n) for n in "RGB"], -1)
    save(np.where(near[..., None], em, BG), p + "_mesh.png")
    print("LAYERS", t, flush=True)
