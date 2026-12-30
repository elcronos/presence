import os

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
import json, os, sys, urllib.request
from concurrent.futures import ThreadPoolExecutor

B = ROOT + "/build/models/"


def get(u):
    return urllib.request.urlopen(
        urllib.request.Request(u, headers={"User-Agent": "asset-fetch/1.0"}), timeout=100
    ).read()


IDS = dict(
    potted_plant_01="1k",
    potted_plant_02="1k",
    calathea_orbifolia_01="1k",
    shrub_01="1k",
    shrub_03="1k",
    searsia_lucida="1k",
    grass_medium_02="1k",
    wild_rooibos_bush="1k",
    leipoldtia_schultzei="1k",
    bar_chair_round_01="1k",
    mid_century_lounge_chair="1k",
    ceramic_vase_02="1k",
    wooden_bowl_01="1k",
    outdoor_table_chair_set_01="1k",
    jacaranda_tree="1k",
    throw_pillows_01="2k",
    shrub_02="1k",
    shrub_04="1k",
    searsia_burchellii="1k",
    didelta_spinosa="1k",
    fern_02="1k",
    wicker_basket_01="1k",
    decorative_book_set_01="1k",
    standing_picture_frame_01="1k",
    wooden_cutting_board="1k",
    garden_hose_wall_mounted_01="1k",
    pachira_aquatica_01="1k",
    round_spectacles="1k",
)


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
