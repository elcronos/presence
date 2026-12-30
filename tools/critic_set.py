"""critic_set.py old_dir new_dir out_dir key.json seed real1.jpg [real2.jpg ...]
Mixes two versions of the same views (same file names in both folders) with real photographs under neutral names,
all cut to 16:9 at 1400 pixels. The key goes to key.json: keep it outside out_dir, which is all the critic may see.
"""

import sys, os, random, json, glob
from PIL import Image

old, new, out, key, seed, *real = sys.argv[1:]
os.makedirs(out, exist_ok=True)
if os.listdir(out):
    sys.exit(out + " is not empty")
if os.path.dirname(os.path.abspath(key)) == os.path.abspath(out):
    sys.exit("keep the key outside " + out)
N = sorted(
    {os.path.basename(p) for p in glob.glob(old + "/*.jpg")}
    & {os.path.basename(p) for p in glob.glob(new + "/*.jpg")}
)
L = [(f"{d}/{n}", w, n) for n in N for d, w in ((old, "old"), (new, "new"))] + [
    (p, "real", os.path.basename(p)) for p in real
]
random.Random(int(seed)).shuffle(L)
K = {}
for i, (p, w, n) in enumerate(L):
    m = Image.open(p).convert("RGB")
    h = min(m.height, int(m.width * 9 / 16))
    y = (m.height - h) // 2
    m.crop((0, y, m.width, y + h)).resize((1400, 788), Image.LANCZOS).save(
        f"{out}/p_{i+1:02d}.jpg", quality=92
    )
    K[f"p_{i+1:02d}"] = [n, w]
json.dump(K, open(key, "w"), indent=1)
print(len(N), "views in two versions and", len(real), "photographs in", out)
