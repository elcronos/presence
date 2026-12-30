"""Base skin weights from the CC0 game_engine rig -> w0.npy. Run after build_bones.py.
Full order: build_bones, base_weights, hand_geo, hand_mesh, nails, watch, hand_tex hand|arm, garment_rest, garment_sim (trousers bind|seat|seat2, shirt bind|bind2|seat|seat2|elb), garment_finish, misc_tex, assemble, review.
"""

from skin import *

d = pickle.load(open(W + "stage0.pkl", "rb"))
P = d["P"]
rg = Rig(json.load(open(W + "bones0.json")))
w = json.load(open(MP + "rigs/standard/weights.game_engine.json"))["weights"]
A = np.zeros((len(P), len(rg.n)))
for k, l in w.items():
    if k in rg.i:
        for i, x in l:
            A[i, rg.i[k]] = x
A /= np.maximum(A.sum(1, keepdims=True), 1e-9)
np.save(W + "w0.npy", A)
