import os

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
import json, os, sys, urllib.request
from concurrent.futures import ThreadPoolExecutor

B = ROOT + "/build/models/"


def get(u):
    return urllib.request.urlopen(
        urllib.request.Request(u, headers={"User-Agent": "asset-fetch/1.0"}), timeout=100
    ).read()


IDS = {
    k: "1k"
    for k in "island_tree_01 island_tree_02 rubber_boots binder_notebook dandelion_01 fishermans_hat food_apple_01 garden_gloves_01 tea_set_01 watering_can_metal_01 wicker_basket_02 bananas wine_bottles_01 multi_cleaner_bottle wooden_spoon jug_01 food_avocado_01 croissant yellow_onion office_notepads stationery_supplies football cardboard_box_01 Ukulele_01 binoculars Camera_01 gamepad postcard_set_01 modified_thermos wooden_bowl_02 plastic_broom magnifying_glass_01 alarm_clock_01 lambis_shell ceramic_vase_04 folding_wooden_stool measuring_tape_01 periwinkle_plant wild_rooibos_bush othonna_cerarioides flower_gazania bark_debris_01 dry_branches_medium_01 shrub_sorrel_01 grass_bermuda_01 weed_plant_02".split()
}


def one(kv):
    k, r = kv
    b = json.loads(get("https://api.polyhaven.com/files/" + k))["blend"][r]["blend"]
    d = B + k + "/"
    os.makedirs(d + "textures", exist_ok=True)
    for n, v in [(k + ".blend", b)] + list(b.get("include", {}).items()):
        p = os.path.normpath(d + n)
        if not p.startswith(os.path.normpath(d)):
            continue
        os.makedirs(os.path.dirname(p), exist_ok=True)
        if not os.path.exists(p):
            open(p, "wb").write(get(v["url"]))
    return k


with ThreadPoolExecutor(4) as ex:
    print(list(ex.map(one, IDS.items())))
# the olive stands on a scanned old trunk seen from an arm's length, so that one gets its bark at 4k
d = B + "island_tree_01/textures/"
inc = json.loads(get("https://api.polyhaven.com/files/island_tree_01"))["blend"]["4k"]["blend"]["include"]
for n, v in inc.items():
    q = d + os.path.basename(n)
    if any(w in q for w in ("_01_diff_4k", "_01_nor_gl_4k", "_01_rough_4k")) and not os.path.exists(q):
        open(q, "wb").write(get(v["url"]))
