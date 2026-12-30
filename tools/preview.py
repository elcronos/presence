import os

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
# pv.py out t,... width spp upgraded(0/1) [x0,x1,y0,y1] : preview from the clip's own poses
import sys, os

sys.path.insert(0, (ROOT + "/pipeline/env"))
a = sys.argv[1:]
from look import *
import photo, json, time

bpy.ops.wm.open_mainfile(filepath=(ROOT + "/build/env.blend"))
for o in list(bpy.context.scene.collection.objects):
    bpy.data.objects.remove(o)
shade()
lights()
(photo.improve() if a[4] == "1" else None)
W = int(a[2])
setup(W, W * 9 // 16, int(a[3]))
s = bpy.context.scene
s.cycles.denoising_prefilter = "ACCURATE"
s.cycles.denoising_input_passes = "RGB_ALBEDO_NORMAL"
for o in bpy.data.collections["mug"].objects:
    o.matrix_world = Matrix.Translation(P(-0.62, 0.36, 3.12)) @ o.matrix_world
vs = s.view_settings
vs.look = "AgX - Medium High Contrast"
vs.use_white_balance = True
vs.white_balance_temperature = 4750
vs.white_balance_tint = 10
sys.path.insert(0, (ROOT + "/gs/data"))
import exr, os, subprocess


def shotx(p):
    r = s.render
    im = r.image_settings
    if hasattr(im, "media_type"):
        im.media_type = "MULTI_LAYER_IMAGE"
    im.file_format = "OPEN_EXR_MULTILAYER"
    im.color_depth = "32"
    im.exr_codec = "NONE"
    im.use_exr_interleave = True
    r.filepath = p + ".exr"
    g = lambda ch, e: next(ch[k] for k in ch if k.endswith(e))

    def one():
        bpy.ops.render.render(write_still=True)
        ch = exr.read(p + ".exr")
        return np.stack([g(ch, "Combined.R"), g(ch, "Combined.G"), g(ch, "Combined.B")], -1).copy()

    np.save(p + ".npy", (photo.twopass(one) if a[4] == "1" else one()).astype(np.float16))
    os.remove(p + ".exr")
    subprocess.run(
        [sys.executable, (ROOT + "/tools/eye.py"), p + ".npy", p + ".jpg", str(vs.exposure - 1.25)]
    )


F = json.load(open(os.environ.get("VIEW", (ROOT + "/film/data/view-indoors.json"))))["frames"]
EV = json.load(open(os.environ.get("PLAN", (ROOT + "/tools/walkplan.json"))))["ev"]
if len(a) > 5:
    r = s.render
    r.use_border = True
    r.use_crop_to_border = True
    r.border_min_x, r.border_max_x, r.border_min_y, r.border_max_y = map(float, a[5].split(","))
if len(a) > 6:
    s.cycles.use_denoising = a[6] == "1"
    s.cycles.use_adaptive_sampling = False
c = cam((0, 1, 0), (0, 1, -1), 70)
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
    vs.exposure = 1.25 + float(np.interp(float(t), [e[0] for e in EV], [e[1] for e in EV]))
    q = time.time()
    shotx(f"{a[0]}_{t}")
    print("SHOT", t, round(time.time() - q), flush=True)
