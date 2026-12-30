"""Offline layers for the first-person clip. All of them use the pose the physics simulation gave (tools/walk.mjs).
pov.py keys  walk.json outdir width fov spp t0,t1,...   still room from the visitor's eye without the sun's direct light, linear colour + depth
pov.py body  walk.json outdir width fov spp first last step   the visitor alone, lit by the room, with coverage
pov.py sun   walk.json outdir width fov spp t0,t1,...   the part of that light which comes straight from the sun
pov.py bkeys walk.json outdir width fov spp t0,t1,...   the visitor lit well at a few moments, looking down at the lap
pov.py bodyt walk.json outdir width fov spp first last step   the visitor in every frame, wearing the light of the bkeys (in outdir), so skin cannot flicker
pov.py shade walk.json outdir width fov spp first last step   how much of the sun the visitor lets through
pov.py full  walk.json outdir width fov spp first last step   the visitor in the room, traced whole: the reference for the layers
pov.py lut   out.f32   the view transform (AgX, exposure, white balance) as a 65^3 table over log2 light, -12..+8 stops
"""

import os

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
import sys, os, json, time, struct
from look import *

B = ROOT + "/build/"
A = ROOT + "/web/assets/"
mode = sys.argv[1]


def grade():
    vs = bpy.context.scene.view_settings
    vs.view_transform = "AgX"
    vs.look = "AgX - Medium High Contrast"
    vs.exposure = 1.25
    vs.use_white_balance = True
    vs.white_balance_temperature = 4750
    vs.white_balance_tint = 10


if mode == "lut":
    grade()
    n = 65
    g = np.exp2(np.linspace(-12, 8, n))
    b, gg, r = np.meshgrid(g, g, g, indexing="ij")
    px = np.stack([r, gg, b, np.ones_like(r)], -1).reshape(n * n, n, 4)[::-1]
    im = bpy.data.images.new("l", n, n * n, float_buffer=True)
    im.colorspace_settings.name = "Linear Rec.709"
    im.pixels.foreach_set(px.astype(np.float32).ravel())
    s = bpy.context.scene.render.image_settings
    s.file_format = "PNG"
    s.color_mode = "RGB"
    s.color_depth = "16"
    im.save_render(sys.argv[2] + ".png")
    sys.exit()
W_ = json.load(open(sys.argv[2]))["frames"]
out, W, fov, spp = sys.argv[3], int(sys.argv[4]), float(sys.argv[5]), int(sys.argv[6])
os.makedirs(out, exist_ok=True)
bpy.ops.wm.open_mainfile(filepath=B + "env.blend")
for o in list(bpy.context.scene.collection.objects):
    bpy.data.objects.remove(o)
shade()
lights()
if os.environ.get("PHOTO") == "1":
    import photo

    photo.improve()
setup(W, W * 9 // 16, spp)
s = bpy.context.scene
r = s.render
s.cycles.adaptive_threshold = 0.03
s.cycles.denoising_prefilter = "ACCURATE"
s.cycles.denoising_input_passes = "RGB_ALBEDO_NORMAL"
mug0 = [(o, o.matrix_world.copy()) for o in bpy.data.collections["mug"].objects]
for o, m in mug0:
    o.matrix_world = Matrix.Translation(P(-0.62, 0.36, 3.12)) @ m
im = r.image_settings
if hasattr(im, "media_type"):
    im.media_type = "MULTI_LAYER_IMAGE"
im.file_format = "OPEN_EXR_MULTILAYER"
im.color_depth = "32"
im.exr_codec = "NONE"
im.use_exr_interleave = True
vl = s.view_layers[0]
c = cam((0, 1, 0), (0, 1, -1), fov)
if mode in ("sun", "shade"):  # direct sun alone: no sky, no lamps, no bounces, so little noise is left
    s.cycles.use_denoising = mode == "sun"
    s.cycles.use_adaptive_sampling = False
    for k in ("max_bounces", "diffuse_bounces", "glossy_bounces", "transmission_bounces"):
        setattr(s.cycles, k, 0)
    s.world = bpy.data.worlds.new("dark")
    s.world.use_nodes = True
    s.world.node_tree.nodes["Background"].inputs[1].default_value = 0
    for o in bpy.data.objects:
        if o.type == "LIGHT" and o.data.type != "SUN":
            o.hide_render = True
        if mode == "shade" and o.type == "MESH":
            o.visible_shadow = False  # only the visitor blocks the sun here
if (
    mode == "keys" and os.environ.get("SPLIT", "0") == "1"
):  # the sun reaches surfaces only from the second bounce on; its direct part is the 'sun' layer
    l = bpy.data.lights["sun"]
    l.use_nodes = True
    nt = l.node_tree
    e = next(n for n in nt.nodes if n.type == "EMISSION")
    lp = nt.nodes.new("ShaderNodeLightPath")
    m = nt.nodes.new("ShaderNodeMath")
    m.operation = "GREATER_THAN"
    m.inputs[1].default_value = 1.5
    nt.links.new(lp.outputs["Ray Depth"], m.inputs[0])
    nt.links.new(m.outputs[0], e.inputs["Strength"])


def quat(q):
    x, y, z, w = q
    return np.array(
        [
            [1 - 2 * (y * y + z * z), 2 * (x * y - w * z), 2 * (x * z + w * y)],
            [2 * (x * y + w * z), 1 - 2 * (x * x + z * z), 2 * (y * z - w * x)],
            [2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x * x + y * y)],
        ]
    )


def place(f):
    R = quat(f["q"])
    e = f["eye"]
    b = lambda v: (v[0], -v[2], v[1])
    X, Y, Z = (b(R[:, i]) for i in range(3))
    o = b(e)
    c.matrix_world = Matrix([[X[i], Y[i], Z[i], o[i]] for i in range(3)] + [[0, 0, 0, 1]])


sys.path.insert(0, (ROOT + "/gs/data"))
import exr


def shoot(p, names):
    r.filepath = p + ".exr"
    bpy.ops.render.render(write_still=True)
    ch = exr.read(p + ".exr")
    g = lambda e: next(ch[k] for k in ch if k.endswith(e))
    a = np.stack([g(n) for n in names], -1)
    os.remove(p + ".exr")
    return a


# ---- the visitor, skinned from body.pbin exactly as the engine does it
b = open(A + "body.pbin", "rb").read()
n = struct.unpack_from("<I", b, 4)[0]
j = json.loads(b[8 : 8 + n])
o0 = (8 + n + 15) // 16 * 16
T = {"f32": "<f4", "u32": "<u4", "u8": "u1", "i16": "<i2"}
S = {
    k: np.frombuffer(b, T[v["type"]], v["count"] * v["n"], o0 + v["offset"]).reshape(-1, v["n"])
    for k, v in j["streams"].items()
}
ME = j["meta"]
BO = json.load(open(A + "bones.json"))
BO = BO if isinstance(BO, list) else BO["bones"]
IX = {q["name"]: i for i, q in enumerate(BO)}


def octd(a):
    a = a / 32767.0
    z = 1 - np.abs(a).sum(1)
    n = np.concatenate([a, z[:, None]], 1)
    m = z < 0
    n[m, :2] = ((1 - np.abs(a[:, ::-1])) * np.where(a >= 0, 1, -1))[m]
    return n / np.linalg.norm(n, axis=1, keepdims=True)


N0 = octd(S["nrm"]) if S["nrm"].shape[1] == 2 else S["nrm"].astype(float)
SN = {k: octd(S[k + "_nrm"]) for k in ("shape_elbow_l", "shape_elbow_r", "shape_seated")}


def skin(bone):
    M = np.array(bone).reshape(-1, 4, 4).transpose(0, 2, 1)
    ang = lambda a, b: math.acos(max(-1, min(1, (np.trace(M[IX[a]][:3, :3].T @ M[IX[b]][:3, :3]) - 1) / 2)))
    R = math.pi / 180
    cl = lambda x: max(0, min(1, x))
    w = dict(
        shape_elbow_l=cl(ang("upperarm_l", "lowerarm_l") / 62 / R),
        shape_elbow_r=cl(ang("upperarm_r", "lowerarm_r") / 62 / R),
        shape_seated=cl((ang("pelvis", "thigh_l") + ang("pelvis", "thigh_r")) / 2 / 84 / R),
    )
    q = S["pos"].astype(float)
    nn = N0.copy()
    for k, v in w.items():
        if v > 0:
            q = q + v * S[k]
            nn = nn + v * (SN[k] - N0)
    A_ = (M[S["joints"]] * (S["weights"] / 255.0)[..., None, None]).sum(1)
    return np.einsum("nij,nj->ni", A_[:, :3, :3], q) + A_[:, :3, 3], np.einsum(
        "nij,nj->ni", A_[:, :3, :3], nn
    )


def mat(name, a, t):
    m = bpy.data.materials.new("body_" + name)
    m.use_nodes = True
    nt = m.node_tree
    p = nt.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = (*a.get("baseColorLinear", (0.5, 0.5, 0.5)), 1)
    p.inputs["Roughness"].default_value = a.get("roughness", a.get("roughnessIfNoOrm", 0.6))
    p.inputs["Metallic"].default_value = a.get("metallic", 0)
    L = nt.links

    def img(f, cs):
        k = nt.nodes.new("ShaderNodeTexImage")
        k.image = bpy.data.images.load(A + f, check_existing=True)
        k.image.colorspace_settings.name = cs
        return k

    if "albedo" in t:
        i = img(t["albedo"], "sRGB")
        k = i.outputs[0]
        if name.startswith(
            "skin"
        ):  # a lighter tan than the engine's: traced skin already warms itself by scattering
            g = nt.nodes.new("ShaderNodeRGBCurve") if False else nt.nodes.new("ShaderNodeVectorMath")
            g.operation = (
                "POWER"
                if "POWER" in [e.identifier for e in g.bl_rna.properties["operation"].enum_items]
                else "MULTIPLY"
            )
            g.inputs[1].default_value = (1.08, 1.05, 0.98) if g.operation == "POWER" else (0.80, 0.74, 0.72)
            L.new(k, g.inputs[0])
            k = g.outputs[0]
            q = nt.nodes.new("ShaderNodeVectorMath")
            q.operation = "SCALE"
            q.inputs["Scale"].default_value = 0.92
            L.new(k, q.inputs[0])
            k = q.outputs[0]
        L.new(k, p.inputs["Base Color"])
        if a.get("alphaMask"):
            L.new(i.outputs[1], p.inputs["Alpha"])
    if "normal" in t:
        i = img(t["normal"], "Non-Color")
        q = nt.nodes.new("ShaderNodeNormalMap")
        L.new(i.outputs[0], q.inputs[1])
        L.new(q.outputs[0], p.inputs["Normal"])
    if "orm" in t:
        i = img(t["orm"], "Non-Color")
        q = nt.nodes.new("ShaderNodeSeparateColor")
        L.new(i.outputs[0], q.inputs[0])
        L.new(q.outputs[1], p.inputs["Roughness"])
    if name.startswith(
        "trousers"
    ):  # the twill itself: diagonal ribs under 2 mm apart and slubby yarn, too fine for the texture
        N = nt.nodes.new
        uv = N("ShaderNodeUVMap")
        wv = N("ShaderNodeTexWave")
        wv.bands_direction = "DIAGONAL"
        wv.inputs["Scale"].default_value = 2 * math.pi / 20 * (1 / (0.0024 * 3.82)) * 2.3
        wv.inputs["Distortion"].default_value = 1.2
        wv.inputs["Detail Scale"].default_value = 2.5
        L.new(uv.outputs[0], wv.inputs["Vector"])
        mp = N("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (900, 60, 1)
        L.new(uv.outputs[0], mp.inputs[0])
        nz = N("ShaderNodeTexNoise")
        nz.inputs["Scale"].default_value = 1
        nz.inputs["Detail"].default_value = 3
        L.new(mp.outputs[0], nz.inputs["Vector"])
        ad = N("ShaderNodeMath")
        ad.operation = "MULTIPLY_ADD"
        ad.inputs[1].default_value = 0.55
        L.new(wv.outputs["Fac"], ad.inputs[0])
        L.new(nz.outputs[0], ad.inputs[2])
        bp = N("ShaderNodeBump")
        bp.inputs["Strength"].default_value = 0.55
        bp.inputs["Distance"].default_value = 0.0006
        L.new(ad.outputs[0], bp.inputs["Height"])
        old = p.inputs["Normal"].links[0].from_socket if p.inputs["Normal"].links else None
        if old:
            L.new(old, bp.inputs["Normal"])
        L.new(bp.outputs[0], p.inputs["Normal"])
        rg = N("ShaderNodeMapRange")
        rg.inputs[1].default_value = 0.35
        rg.inputs[2].default_value = 1.15
        rg.inputs[3].default_value = 0.90
        rg.inputs[4].default_value = 1.07
        L.new(ad.outputs[0], rg.inputs[0])
        sc = N("ShaderNodeVectorMath")
        sc.operation = "SCALE"
        L.new(k, sc.inputs[0])
        L.new(rg.outputs[0], sc.inputs["Scale"])
        L.new(sc.outputs[0], p.inputs["Base Color"])
        p.inputs["Sheen Weight"].default_value = 0.12
    if name.startswith("skin"):
        p.inputs["Subsurface Weight"].default_value = 1
        p.inputs["Subsurface Radius"].default_value = (0.003, 0.001, 0.0006)
        p.inputs["Subsurface Scale"].default_value = 1
    if "glass" in name:
        p.inputs["Transmission Weight"].default_value = 1
        p.inputs["IOR"].default_value = 1.12
    return m


idx = S["idx"].ravel()
PT = []
flip = lambda v: np.stack([v[:, 0], -v[:, 2], v[:, 1]], 1)


def key_of(q):
    k = q.get("textures", q.get("texture", "")) or ""
    key = q["material"] + "/" + str(k)
    if key not in MT:
        MT[key] = mat(
            key,
            ME["materials"].get(q["material"], {}),
            {} if q["material"] in ("button", "thread", "thread_dark") else ME["textures"].get(k, {}),
        )
    return MT[key]


MT = {}
byname = {q["name"]: q for q in ME["parts"] if q["indexCount"]}
GR = [[byname.pop("hand_" + k), byname.pop("forearm_" + k)] for k in "lr"] + [
    [q] for q in byname.values()
]  # hand and forearm are one object, so light scatters across the wrist
for g in GR:
    ids = np.concatenate([np.arange(q["firstVertex"], q["firstVertex"] + q["vertexCount"]) for q in g])
    F = []
    mi = []
    b0 = 0
    for n_, q in enumerate(g):
        t = (
            idx[q["firstIndex"] : q["firstIndex"] + q["indexCount"]].reshape(-1, 3).astype(np.int32)
            - q["firstVertex"]
            + b0
        )
        F.append(t)
        mi += [n_] * len(t)
        b0 += q["vertexCount"]
    F = np.concatenate(F)
    me = bpy.data.meshes.new(g[0]["name"])
    me.from_pydata(S["pos"][ids].tolist(), [], F.tolist())
    l = me.uv_layers.new(name="UVMap")
    vi = np.empty(len(me.loops), np.int32)
    me.loops.foreach_get("vertex_index", vi)
    l.data.foreach_set("uv", S["uv"][ids][vi].astype(np.float32).ravel())
    me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), bool))
    for q in g:
        me.materials.append(key_of(q))
    me.polygons.foreach_set("material_index", np.array(mi, np.int32))
    o = bpy.data.objects.new("visitor_" + g[0]["name"], me)
    s.collection.objects.link(o)
    PT.append((o, ids, F))
    o["head"] = bool(g[0].get("hideInFirstPerson"))
    if o["head"]:
        o.visible_camera = False  # casts a shadow, is never in front of its own eyes
from mathutils.bvhtree import BVHTree


def tuck(P_, N_):
    """Trouser folds that lie over a hand are pressed down until they are under it."""
    tr = next(x for x in PT if x[0].name == "visitor_trousers")
    V = P_[tr[1]]
    NN = N_[tr[1]]
    d = np.zeros(len(V))
    for k in "lr":
        h = next(x for x in PT if x[0].name == "visitor_hand_" + k)
        H_ = P_[h[1]]
        t = BVHTree.FromPolygons(H_.tolist(), h[2].tolist())
        lo, hi = H_.min(0) - 0.02, H_.max(0) + 0.02
        for i in np.nonzero(((V > lo) & (V < hi)).all(1))[0]:
            v = Vector(V[i])
            n = Vector(-NN[i]).normalized()
            far = 0
            c = v + n * 1e-5
            left = 0.035
            for _ in range(6):
                hit = t.ray_cast(c, n, left)
                if hit[0] is None:
                    break
                far = (hit[0] - v).length
                c = hit[0] + n * 1e-5
                left = 0.035 - far
                if left <= 0:
                    break
            if far:
                d[i] = max(d[i], far + 0.0015)
    E_ = tr[2]
    a = np.concatenate([E_[:, 0], E_[:, 1], E_[:, 2]])
    b = np.concatenate([E_[:, 1], E_[:, 2], E_[:, 0]])
    a, b = np.concatenate([a, b]), np.concatenate([b, a])
    cnt = np.maximum(np.bincount(a, minlength=len(d)), 1)
    must = d.copy()
    for _ in range(12):
        d = np.maximum(must, 0.97 * np.bincount(a, weights=d[b], minlength=len(d)) / cnt)
    P_[tr[1]] = V - NN / np.linalg.norm(NN, axis=1, keepdims=True) * d[:, None]
    return int((must > 0).sum())


def pose(f):
    q, nn = skin(f["bone"])
    q = flip(q)
    nn = flip(nn)
    pose.n = tuck(q, nn) if f.get("mode", 0) < 2 else 0
    for o, ids, _ in PT:
        o.data.vertices.foreach_set("co", q[ids].astype(np.float32).ravel())
        if o.name.startswith(("visitor_hand_l", "visitor_hand_r", "visitor_foot", "visitor_neck")):
            m = nn[ids]
            o.data.normals_split_custom_set_from_vertices(
                (m / np.linalg.norm(m, axis=1, keepdims=True)).tolist()
            )
        o.data.update()
        o.update_tag()


if (
    mode == "mask"
):  # what each pixel shows, for the breeze in tools/pov.cpp: 1 olive leaves, 2 olive wood, 3 shrubs, 4 trees beyond the fence, 5 curtains, 6 grass, 7 the plant indoors (leaves, but no wind)
    vl.use_pass_object_index = True
    s.cycles.use_denoising = False
    s.cycles.samples = 1
    s.cycles.max_bounces = 0
    r.film_transparent = False
    for o in bpy.data.objects:
        n = o.name.split(".")[0]
        o.pass_index = (
            1
            if n.startswith("olive_leaves")
            else (
                2
                if n.startswith("olive_wood")
                else (
                    5
                    if n.startswith("sheer")
                    else (
                        6
                        if n.startswith(("ti", "lv_tuft", "lv_weed")) and o.name != "tint"
                        else (
                            3
                            if n.startswith(("veg", "shrub_fill")) and n != "veg_chips"
                            else 4 if n.startswith("dist") else 7 if n.startswith("plant_a") else 0
                        )
                    )
                )
            )
        )
        if n in ("glass_fixed", "glass_slide"):
            o.visible_camera = False
    for i, t in enumerate(sys.argv[7].split(",")):
        f = min((q for q in W_ if "bone" in q), key=lambda q: abs(q["t"] - float(t)))
        p = f"{out}/k{i}"
        place(f)
        pose(f)
        r.filepath = p + ".m.exr"
        bpy.ops.render.render(write_still=True)
        ch = exr.read(p + ".m.exr")
        a = next(ch[k] for k in ch if "Index" in k)
        os.remove(p + ".m.exr")
        np.rint(a).astype(np.uint8).tofile(p + ".w")
        print("MASK", i, np.bincount(np.rint(a).astype(int).ravel(), minlength=8).tolist(), flush=True)
    sys.exit()
if mode in ("keys", "sun"):
    for o, _, _ in PT:
        o.hide_render = (
            os.environ.get("HIDE") == "1"
        )  # HIDE=1: nobody in the room, so no reflection or shade of them either
    for o, _, _ in PT:
        o.visible_camera = False  # the visitor darkens and tints the room around them but is drawn separately
    vl.use_pass_z = True
    panes = [o for o in bpy.data.objects if o.name in ("glass_fixed", "glass_slide")]
    print("PANES", [o.name for o in panes])
    if (
        os.environ.get("BACK") == "1"
    ):  # the layer behind: what stands close is see-through to the camera but still shades and mirrors, so a gap between leaves can show what is really there
        n_ = 0
        for o in bpy.data.objects:
            if o.type in ("MESH", "CURVE", "FONT") and (
                o.name.startswith(("olive", "sheer"))
                or o.users_collection
                and o.users_collection[0].name in ("interior", "glass_fixed", "glass_door", "mug")
                and not o.name.startswith(("board", "rug", "wall", "ceil", "floor"))
            ):
                o.visible_camera = False
                n_ += 1
        print("BACK hides", n_)
    for i, t in enumerate(sys.argv[7].split(",")):
        f = min((q for q in W_ if "bone" in q), key=lambda q: abs(q["t"] - float(t)))
        p = f"{out}/k{i}"
        if os.path.exists(p + (".sun" if mode == "sun" else ".json")):
            continue
        place(f)
        pose(f)
        t0 = time.time()
        if mode == "sun":
            shoot(p, ["Combined.R", "Combined.G", "Combined.B"]).astype("<f2").tofile(p + ".sun")
            print("SUN", i, round(time.time() - t0), "s", flush=True)
            continue
        one = lambda: shoot(p, ["Combined.R", "Combined.G", "Combined.B"]).copy()
        (photo.twopass(one) if os.environ.get("PHOTO") == "1" else one()).astype("<f2").tofile(
            p + ".rgb"
        )  # window glass: what is seen through it and what it mirrors, each traced clean
        # depth of what is seen through the panes, not of the panes, so the garden moves as a garden
        for o in panes:
            o.visible_camera = False
        s.cycles.samples = 1
        s.cycles.use_denoising = False
        r.filepath = p + ".exr"
        bpy.ops.render.render(write_still=True)
        ch = exr.read(p + ".exr")
        next(ch[k] for k in ch if "Depth" in k).astype("<f4").tofile(p + ".z")
        os.remove(p + ".exr")
        s.cycles.samples = spp
        s.cycles.use_denoising = True
        for o in panes:
            o.visible_camera = True
        json.dump(dict(t=f["t"], eye=f["eye"], R=quat(f["q"]).tolist()), open(p + ".json", "w"))
        print("KEY", i, f["t"], round(time.time() - t0), "s", flush=True)
    sys.exit()
LAP = quat(
    [-0.4226, 0, 0, 0.9063]
)  # 50 degrees down, towards the garden: every bkey looks this way, so all of them see the hands, legs and shirt


def aimlap(f):
    b = lambda v: (v[0], -v[2], v[1])
    X, Y, Z = (b(LAP[:, i]) for i in range(3))
    o = b(f["eye"])
    c.matrix_world = Matrix([[X[i], Y[i], Z[i], o[i]] for i in range(3)] + [[0, 0, 0, 1]])


if mode == "bkeys":
    r.film_transparent = True
    for o in bpy.data.objects:
        if o.type == "MESH" and not o.name.startswith("visitor_"):
            o.is_holdout = True
    s.cycles.adaptive_threshold = 0.008
    for i, t in enumerate(sys.argv[7].split(",")):
        f = min((q for q in W_ if "bone" in q), key=lambda q: abs(q["t"] - float(t)))
        p = f"{out}/bk{i}"
        t0 = time.time()
        if os.path.exists(p + ".json"):
            continue
        pose(f)
        aimlap(f)
        a = shoot(p, ["Combined.R", "Combined.G", "Combined.B", "Combined.A"])
        H = a.shape[0]
        # colour without coverage, grown outwards past the outline so that no background is ever looked up
        w = (a[..., 3] > 0.98).astype(float)
        C = a[..., :3] * w[..., None]
        tot = C.copy()
        W0 = w.copy()
        for _ in range(24):
            box = lambda z: sum(np.roll(np.roll(z, dy, 0), dx, 1) for dy in (-1, 0, 1) for dx in (-1, 0, 1))
            n9 = box(W0)
            g = box(tot) / np.maximum(n9, 1)[..., None]
            new = (W0 == 0) & (n9 > 0)
            tot[new] = g[new]
            W0[new] = 1
        im = bpy.data.images.new("b", W, H, float_buffer=True, alpha=False)
        im.colorspace_settings.name = "Linear Rec.709"
        im.pixels.foreach_set(np.concatenate([tot, np.ones((H, W, 1))], -1)[::-1].astype(np.float32).ravel())
        im.filepath_raw = p + ".exr"
        im.file_format = "OPEN_EXR"
        im.save()
        json.dump(dict(t=f["t"], fov=fov), open(p + ".json", "w"))
        print("BKEY", i, f["t"], round(time.time() - t0), "s", flush=True)
    sys.exit()
if mode == "bodyt":
    K = []
    while os.path.exists(f"{out}/bk{len(K)}.json"):
        K.append(json.load(open(f"{out}/bk{len(K)}.json")))
    allT = []
    n0 = 0
    for o, ids, F in PT:
        if not o["head"]:
            allT.append(np.stack([ids[F[:, 0]], ids[F[:, 1]], ids[F[:, 2]]], 1))
    allT = np.concatenate(allT)
    BK = [bpy.data.images.load(f"{out}/bk{i}.exr") for i in range(len(K))]
    for im_ in BK:  # parts of the body no key saw take the colour around them instead of black
        w_, h_ = im_.size
        px = np.empty(w_ * h_ * 4, np.float32)
        im_.pixels.foreach_get(px)
        px = px.reshape(h_, w_, 4)
        ok = (px[..., :3].max(-1) > 0).astype(np.float32)
        lv = [(px[..., :3] * ok[..., None], ok)]
        while min(lv[-1][1].shape) > 2:
            C_, w1 = lv[-1]
            h2, w2 = C_.shape[0] // 2 * 2, C_.shape[1] // 2 * 2
            g4 = lambda z: z[:h2:2, :w2:2] + z[1:h2:2, :w2:2] + z[:h2:2, 1:w2:2] + z[1:h2:2, 1:w2:2]
            ws = g4(w1)
            lv.append((g4(C_ * w1[..., None]) / np.maximum(ws, 1e-6)[..., None], (ws > 0).astype(np.float32)))
        F_ = lv[-1][0]
        for C_, w1 in lv[-2::-1]:
            yy = np.minimum(np.arange(C_.shape[0]) // 2, F_.shape[0] - 1)
            xx = np.minimum(np.arange(C_.shape[1]) // 2, F_.shape[1] - 1)
            F_ = np.where(w1[..., None] > 0, C_, F_[yy][:, xx])
        px[..., :3] = F_
        px[..., 3] = 1
        im_.pixels.foreach_set(px.ravel())
        im_.update()
    for i, k in enumerate(
        K
    ):  # where every point of the body sits in that key, and whether it is in plain view there
        f = min((q for q in W_ if "bone" in q), key=lambda q: abs(q["t"] - k["t"]))
        q, nn = skin(f["bone"])
        q = flip(q)
        nn = flip(nn)
        tuck(q, nn)
        e = np.array([f["eye"][0], -f["eye"][2], f["eye"][1]])
        d = q - e
        ax = [np.array([LAP[0, j], -LAP[2, j], LAP[1, j]]) for j in range(3)]
        z = -(d @ ax[2])
        foc = 0.5 / math.tan(math.radians(k["fov"]) / 2)
        z = np.where(z < 0.02, 0.02, z)
        k["uv"] = np.stack(
            [0.5 + (d @ ax[0]) / z * foc, 0.5 + (d @ ax[1]) / z * foc * W / (W * 9 // 16)], 1
        ).astype(np.float32)
        ln = np.linalg.norm(d, axis=1)
        bv = BVHTree.FromPolygons(q.tolist(), allT.tolist())
        u = d / ln[:, None]
        ev = Vector(e)
        vis = np.ones(len(q), np.float32)
        used = np.unique(allT)
        for j in used:
            h = bv.ray_cast(ev, Vector(u[j]), ln[j] - 0.0025)
            if h[0] is not None:
                vis[j] = 0
        k["vis"] = vis
        print("MAP", i, round(float(vis[used].mean()), 2), flush=True)
    m = bpy.data.materials.new("carried")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    N = nt.nodes.new
    L = nt.links
    su = sw = None
    for i in range(len(K)):
        u = N("ShaderNodeUVMap")
        u.uv_map = f"k{i}"
        t = N("ShaderNodeTexImage")
        t.image = BK[i]
        t.extension = "EXTEND"
        t.interpolation = "Cubic"
        L.new(u.outputs[0], t.inputs[0])
        at = N("ShaderNodeAttribute")
        at.attribute_name = f"w{i}"
        v = N("ShaderNodeVectorMath")
        v.operation = "SCALE"
        L.new(t.outputs[0], v.inputs[0])
        L.new(at.outputs["Fac"], v.inputs["Scale"])
        if su is None:
            su, sw = v.outputs[0], at.outputs["Fac"]
        else:
            x = N("ShaderNodeVectorMath")
            L.new(su, x.inputs[0])
            L.new(v.outputs[0], x.inputs[1])
            y = N("ShaderNodeMath")
            L.new(sw, y.inputs[0])
            L.new(at.outputs["Fac"], y.inputs[1])
            su, sw = x.outputs[0], y.outputs[0]
    dv = N("ShaderNodeMath")
    dv.operation = "DIVIDE"
    dv.inputs[0].default_value = 1
    L.new(sw, dv.inputs[1])
    v = N("ShaderNodeVectorMath")
    v.operation = "SCALE"
    L.new(su, v.inputs[0])
    L.new(dv.outputs[0], v.inputs["Scale"])
    em = N("ShaderNodeEmission")
    L.new(v.outputs[0], em.inputs[0])
    mo = N("ShaderNodeOutputMaterial")
    L.new(em.outputs[0], mo.inputs[0])
    for o, ids, F in PT:
        if o["head"]:
            o.hide_render = True
            continue
        me = o.data
        me.materials.clear()
        me.materials.append(m)
        me.polygons.foreach_set("material_index", np.zeros(len(me.polygons), np.int32))
        vi = np.empty(len(me.loops), np.int32)
        me.loops.foreach_get("vertex_index", vi)
        for l in list(me.uv_layers):
            me.uv_layers.remove(l)
        for i, k in enumerate(K):
            l = me.uv_layers.new(name=f"k{i}")
            l.data.foreach_set("uv", k["uv"][ids][vi].ravel())
            me.attributes.new(f"w{i}", "FLOAT", "POINT")
    s.cycles.use_denoising = False
    s.cycles.use_adaptive_sampling = False
    for kk in ("max_bounces", "diffuse_bounces", "glossy_bounces", "transmission_bounces"):
        setattr(s.cycles, kk, 0)
    kt = np.array([k["t"] for k in K])

    def carry(f):
        t = min(max(f["t"], kt[0]), kt[-1])
        j = int(np.clip(np.searchsorted(kt, t) - 1, 0, len(kt) - 2))
        u = (t - kt[j]) / (kt[j + 1] - kt[j])
        u = u * u * (3 - 2 * u)
        for i, k in enumerate(K):
            tw = 1 - u if i == j else u if i == j + 1 else 0
            w = tw * (k["vis"] + 1e-3) + 1e-5 * k["vis"] + 1e-7
            for o, ids, _ in PT:
                if not o["head"]:
                    o.data.attributes[f"w{i}"].data.foreach_set("value", w[ids].astype(np.float32))


s.cycles.seed = int(os.environ.get("SEED", "0"))
r.film_transparent = mode != "full"
if mode != "full":
    for o in bpy.data.objects:
        if o.type == "MESH" and not o.name.startswith("visitor_"):
            if mode in ("body", "bodyt"):
                o.is_holdout = True  # furniture in front of the visitor still hides them
            else:
                o.is_shadow_catcher = True
if mode == "shade":
    vl.cycles.use_pass_shadow_catcher = True
for i in range(int(sys.argv[7]), int(sys.argv[8]), int(sys.argv[9])):
    p = f'{out}/{"b" if mode=="bodyt" else mode[0]}{i:04d}.f16'
    if os.path.exists(p):
        continue
    f = min((q for q in W_ if "bone" in q), key=lambda q: abs(q["t"] - i / 24))
    t0 = time.time()
    place(f)
    pose(f)
    mode == "bodyt" and carry(f)
    names = (
        ["Combined.R", "Combined.G", "Combined.B", "Combined.A"]
        if mode in ("body", "full", "bodyt")
        else ["Shadow Catcher.R", "Shadow Catcher.G", "Shadow Catcher.B"]
    )
    try:
        a = shoot(p, names)
    except StopIteration:
        print("CHANNELS", list(exr.read(p + ".exr")))
        raise
    a.astype("<f2").tofile(p + ".tmp")
    os.rename(p + ".tmp", p)
    print(
        mode.upper(),
        i,
        round(time.time() - t0, 1),
        "s",
        "cover",
        float((a[..., -1] > 0.5).mean()) if mode.startswith("body") else float(a.mean()),
        flush=True,
    )
