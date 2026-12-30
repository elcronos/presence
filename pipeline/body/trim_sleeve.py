"""Remove forearm skin that lies deep inside the rolled sleeve, where cloth and skin can cross. Skin still runs 2.5 cm into the opening.
The trouser waist covered by the untucked shirt is removed for the same reason."""

import json, numpy as np, os

W = os.path.expanduser("~/presence/web/assets/")
b = open(W + "body.pbin", "rb").read()
n = int.from_bytes(b[4:8], "little")
j = json.loads(b[8 : 8 + n])
o = (8 + n + 15) & ~15
body = bytearray(b[o:])
D = {"f32": np.float32, "u32": np.uint32}


def S(k):
    d = j["streams"][k]
    return np.frombuffer(body, D[d["type"]], d["n"] * d["count"], d["offset"]).reshape(-1, d["n"])


bones = json.load(open(W + "bones.json"))
B = {x["name"]: x for x in (bones if isinstance(bones, list) else bones["bones"])}
P, I = S("pos"), S("idx")[:, 0]
for q in j["meta"]["parts"]:
    if not q["name"].startswith(("forearm_", "armhair_")):
        continue
    s = q["name"][-1]
    a = np.array(B["lowerarm_" + s]["head"])
    h = np.array(B["hand_" + s]["head"])
    ax = (h - a) / np.linalg.norm(h - a)
    f, c = q["firstIndex"], q["indexCount"]
    t = I[f : f + c].reshape(-1, 3).copy()
    k = ((P[t] - a) @ ax).max(1) > 0.075
    I[f : f + c] = np.concatenate([t[k], t[~k]]).ravel()
    q["indexCount"] = int(k.sum()) * 3
    q["trimmed"] = True
    print(q["name"], len(t), "->", int(k.sum()))
sh = next(q for q in j["meta"]["parts"] if q["name"] == "shirt")
v = P[np.unique(I[sh["firstIndex"] : sh["firstIndex"] + sh["indexCount"]])]
hip = np.array(B["pelvis"]["head"])
v = v[(np.abs(v[:, 0]) < 0.24) & (v[:, 1] < hip[1] + 0.25)]
bn = lambda x: ((np.arctan2(x[:, 0] - hip[0], -(x[:, 2] - hip[2])) / (2 * np.pi) + 0.5) * 36).astype(int) % 36


def hemline(v):
    h = np.array([v[bn(v) == i][:, 1].min(initial=9) for i in range(36)])
    return np.maximum(h, np.maximum(np.roll(h, 1), np.roll(h, -1)))


hem = hemline(v)
print("hem", hem.min().round(3), hem.max().round(3), "pelvis", hip.round(3))
# chest and back skin that only the shirt can see; the open collar shows |x|<4 cm at the front
q = next(q for q in j["meta"]["parts"] if q["name"] == "neck")
f, c = q["firstIndex"], q["indexCount"]
t = I[f : f + c].reshape(-1, 3).copy()
c3 = P[t].mean(1)
k = (c3[:, 1] > 1.43) | ((np.abs(c3[:, 0]) < 0.052) & (c3[:, 2] < 0) & (c3[:, 1] > 1.27))
I[f : f + c] = np.concatenate([t[k], t[~k]]).ravel()
q["indexCount"] = int(k.sum()) * 3
print("neck", len(t), "->", int(k.sum()))
# seated the tail slides up the lap, so a triangle goes only if the seated shirt also lies over it, 18 mm or more in from the hem;
# more than 5 cm above the hem nothing but the shirt is ever in view
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from skin import Rig, lbs
from native import Grid

X = (1, 0, 0)
SEAT = {
    "thigh_l": [(X, 84)],
    "thigh_r": [(X, 84)],
    "calf_l": [(X, 86)],
    "calf_r": [(X, 86)],
    "spine_01": [(X, -4)],
    "spine_02": [(X, 6)],
}
u8 = lambda k: (
    lambda d: np.frombuffer(body, np.uint8, d["n"] * d["count"], d["offset"]).reshape(-1, d["n"])
)(j["streams"][k])
Q = lbs(
    Rig(bones).pose(SEAT)[0],
    (P + S("shape_seated")).astype(float),
    u8("joints"),
    u8("weights") / 255.0,
    S("nrm").astype(float),
)[0]
Ts = I[sh["firstIndex"] : sh["firstIndex"] + sh["indexCount"]].reshape(-1, 3).astype(int)
Ts = Ts[(np.abs(P[Ts][:, :, 0]).max(1) < 0.24) & (P[Ts][:, :, 1].max(1) < hip[1] + 0.25)]
G = Grid(Q, Ts, 0.015)


def covered(t):
    f, _, b = G.closest(Q[t].astype(float).mean(1), 0.08)
    r = (P[Ts[f]] * b[..., None]).sum(1)
    return (f >= 0) & (r[:, 1] > hem[bn(r)] + 0.018)


for q in j["meta"]["parts"]:
    if not q["name"].startswith("trousers"):
        continue
    f, c = q["firstIndex"], q["indexCount"]
    t = I[f : f + c].reshape(-1, 3).copy()
    c3 = P[t].mean(1)
    k = (c3[:, 1] < hem[bn(c3)] + 0.018) | (~covered(t) & (c3[:, 1] < hem[bn(c3)] + 0.05))
    I[f : f + c] = np.concatenate([t[k], t[~k]]).ravel()
    q["indexCount"] = int(k.sum()) * 3
    print(q["name"], len(t), "->", int(k.sum()))
h = json.dumps(j).encode()
g = b[:4] + len(h).to_bytes(4, "little") + h
open(W + "body.pbin", "wb").write(g + b"\0" * (-len(g) % 16) + bytes(body))
