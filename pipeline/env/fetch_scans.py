"""Surface scans for the film, from Poly Haven (CC0): a worn wooden floor, willow bark, pitted limestone and painted plaster. Saved in build/scans."""

import json, os, urllib.request

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))


def get(u):
    return urllib.request.urlopen(
        urllib.request.Request(u, headers={"User-Agent": "asset-fetch/1.0"}), timeout=200
    ).read()


for k, d in (
    ("wood_floor_worn", "wfw"),
    ("bark_willow_02", "bark"),
    ("marble_01", "lime"),
    ("painted_plaster_wall", "plaster"),
):
    f = json.loads(get("https://api.polyhaven.com/files/" + k))
    os.makedirs(f"{ROOT}/build/scans/{d}", exist_ok=True)
    for n in ("Diffuse", "nor_gl", "Rough", "Displacement"):
        p = f"{ROOT}/build/scans/{d}/{n}.jpg"
        m = next(q for q in f if q.lower() == n.lower())
        if not os.path.exists(p):
            open(p, "wb").write(get(f[m]["4k"]["jpg"]["url"]))
        print(p, os.path.getsize(p))
