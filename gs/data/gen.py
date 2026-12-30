"""Calibrated multi-view generator (Cycles CPU).
  python gen.py --scene standin | --blend FILE  --cams cams.json --out DIR [--spp 48] [--test-spp 192] [--threads 2]
Writes DIR/cams.json (OpenCV world-to-camera in the runtime frame) and DIR/<name>.f32:
  H*W*8 float32 = premultiplied linear RGB, alpha, planar depth (m, 0 = none), runtime-frame normal xyz.
Resumable: existing views are skipped. Camera list: [{name,split,cat,pos,target,up?,fovy,w,h}] in the runtime frame.
"""

import bpy, sys, os, json, argparse, time, math, importlib
import numpy as np
from mathutils import Vector, Matrix

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import exr


def main():
    ap = argparse.ArgumentParser()
    A = ap.add_argument
    A("--scene")
    A("--blend")
    A("--cams", required=True)
    A("--out", required=True)
    A("--spp", type=int, default=48)
    A("--test-spp", type=int, default=192)
    A("--threads", type=int, default=2)
    A("--limit", type=int, default=0)
    A("--bounces", type=int, default=6)
    A("--hide", default="", help="comma-separated name prefixes to hide")
    a = ap.parse_args()
    if a.blend:
        bpy.ops.wm.open_mainfile(filepath=os.path.abspath(a.blend))
    else:
        importlib.import_module(a.scene).build()
    for o in bpy.data.objects:
        if a.hide and any(o.name.startswith(p) for p in a.hide.split(",")):
            o.hide_render = True
    s = bpy.context.scene
    r = s.render
    r.engine = "CYCLES"
    c = s.cycles
    c.device = "CPU"
    r.threads_mode = "FIXED"
    r.threads = a.threads
    c.use_denoising = True
    c.denoiser = "OPENIMAGEDENOISE"
    c.max_bounces = a.bounces
    c.use_adaptive_sampling = True
    c.adaptive_threshold = 0.02
    c.sample_clamp_indirect = 10
    c.pixel_filter_type = "BOX" if hasattr(c, "pixel_filter_type") else c.pixel_filter_type
    c.filter_width = 1.0
    r.film_transparent = True
    r.use_persistent_data = True
    r.resolution_percentage = 100
    r.use_motion_blur = False
    r.use_compositing = False
    r.use_sequencer = False
    r.use_border = False
    s.view_settings.exposure = 0
    vl = s.view_layers[0]
    vl.use_pass_z = True
    vl.use_pass_normal = True
    im = r.image_settings
    if hasattr(im, "media_type"):
        im.media_type = "MULTI_LAYER_IMAGE"
    im.file_format = "OPEN_EXR_MULTILAYER"
    im.color_depth = "32"
    im.exr_codec = "NONE"
    im.use_exr_interleave = True
    cd = bpy.data.cameras.new("gs")
    co = bpy.data.objects.new("gs", cd)
    s.collection.objects.link(co)
    s.camera = co
    cd.sensor_fit = "VERTICAL"
    cd.clip_start = 0.01
    cd.clip_end = 500
    cd.dof.use_dof = False
    os.makedirs(a.out, exist_ok=True)
    cams = json.load(open(a.cams))
    out = []
    t0 = time.time()
    deps = bpy.context.evaluated_depsgraph_get()
    for i, v in enumerate(cams):
        if a.limit and i >= a.limit:
            break
        X = lambda p: Vector((p[0], -p[2], p[1]))
        eye = X(v["pos"])
        fwd = (X(v["target"]) - eye).normalized()
        up = X(v.get("up", [0, 1, 0]))
        clear = 1e9  # reject cameras buried in geometry
        for k in range(48):
            y = 1 - 2 * (k + 0.5) / 48
            q = math.sqrt(1 - y * y)
            ph = k * 2.39996
            h = s.ray_cast(deps, eye, Vector((q * math.cos(ph), q * math.sin(ph), y)))
            if h[0]:
                clear = min(clear, (h[1] - eye).length)
        if v["split"] == "train" and clear < 0.12:
            print("skip", v["name"], "clearance", round(clear, 3), flush=True)
            continue
        right = fwd.cross(up).normalized()
        u = right.cross(fwd)
        co.matrix_world = Matrix(
            (
                (right.x, u.x, -fwd.x, eye.x),
                (right.y, u.y, -fwd.y, eye.y),
                (right.z, u.z, -fwd.z, eye.z),
                (0, 0, 0, 1),
            )
        )
        W, H = v["w"], v["h"]
        cd.sensor_height = 24
        cd.lens = 12 / math.tan(math.radians(v["fovy"]) / 2)
        r.resolution_x, r.resolution_y = W, H
        Y = lambda q: [q.x, q.z, -q.y]  # Blender -> runtime
        R = [Y(right), Y(-u), Y(fwd)]
        f = H / 2 / math.tan(math.radians(v["fovy"]) / 2)
        e = v["pos"]
        rec = dict(
            name=v["name"],
            split=v["split"],
            cat=v.get("cat", ""),
            w=W,
            h=H,
            fx=f,
            fy=f,
            cx=W / 2,
            cy=H / 2,
            R=R,
            t=[-sum(R[j][k] * e[k] for k in range(3)) for j in range(3)],
            pos=e,
            clearance=clear,
        )
        p = os.path.join(a.out, v["name"] + ".f32")
        if not os.path.exists(p):
            c.samples = a.spp if v["split"] == "train" else a.test_spp
            r.filepath = os.path.abspath(p + ".exr")
            t = time.time()
            bpy.ops.render.render(write_still=True)
            ch = exr.read(p + ".exr")
            g = lambda e: next(ch[k] for k in ch if k.endswith(e))
            al = g("Combined.A")
            z = g(
                "Depth.Z"
                if any(k.endswith("Depth.Z") for k in ch)
                else "Depth.V" if any(k.endswith("Depth.V") for k in ch) else ".Z"
            )
            n = [g("Normal." + k) for k in "XYZ"]
            z = np.where((z > 400) | (al < 0.02), 0, z)
            np.stack(
                [g("Combined.R"), g("Combined.G"), g("Combined.B"), al, z, n[0], n[2], -n[1]], -1
            ).astype("<f4").tofile(p + ".tmp")
            os.rename(p + ".tmp", p)
            os.remove(p + ".exr")
            rec["seconds"] = time.time() - t
            print(f"{i+1}/{len(cams)} {v['name']} {rec['seconds']:.1f}s", flush=True)
        out.append(rec)
        json.dump(
            dict(
                frame="runtime +Y up, OpenCV camera",
                source=a.blend or a.scene,
                spp=a.spp,
                test_spp=a.test_spp,
                denoiser="OIDN",
                views=out,
            ),
            open(os.path.join(a.out, "cams.json.tmp"), "w"),
            indent=0,
        )
        os.rename(os.path.join(a.out, "cams.json.tmp"), os.path.join(a.out, "cams.json"))
    print("total", time.time() - t0)


main()
