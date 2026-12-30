"""Magazine covers and the framed print, made from our own renders of the house. Titles are invented."""

import os

ROOT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", ".."))
import sys, glob
from PIL import Image, ImageDraw, ImageFont, ImageOps, ImageFilter

T = ROOT + "/build/tex/"
# finished: film/data/tex/mags_photo.png and print_photo.png. To make new ones, give a 4K still of the room and a folder of stills 01, 02 and 10.jpg
K, R = sys.argv[1], sys.argv[2].rstrip("/") + "/"
SE = next(p for p in sorted(glob.glob("/usr/share/fonts/**/*Serif*Bold.ttf", recursive=True)))
SA = next(p for p in sorted(glob.glob("/usr/share/fonts/**/*Sans*.ttf", recursive=True)))


def cover(im, box, title, sub, ink, bg=None, n=1024):
    a = Image.open(im).convert("RGB").crop(box)
    if bg:
        c = Image.new("RGB", (n, n), bg)
        a = ImageOps.fit(a, (n - 180, n - 420))
        c.paste(a, (90, 270))
    else:
        c = ImageOps.fit(a, (n, n))
    d = ImageDraw.Draw(c)
    s = 300
    while d.textlength(title, ImageFont.truetype(SE, s)) > n - 150:
        s -= 4
    d.text((n / 2, 50), title, ink, ImageFont.truetype(SE, s), anchor="mt")
    f = ImageFont.truetype(SA, 24)
    if bg:
        [d.text((90, n - 118 + i * 32), t, ink, f) for i, t in enumerate(sub)]
    else:
        [d.text((70, n - 150 + i * 32), t, ink, f) for i, t in enumerate(sub)]
    return c


V = glob.glob(R + "*.jpg")
W, H = Image.open(K).size
A = Image.new("RGB", (2048, 2048))
A.paste(
    cover(
        K,
        (int(W * 0.30), int(H * 0.15), int(W * 0.80), int(H * 0.95)),
        "SHORELINE",
        ("Issue 14   Houses by the sea", "Quiet rooms, open doors"),
        (48, 40, 34),
        (231, 226, 216),
    ),
    (0, 0),
)
A.paste(
    cover(
        R + "10.jpg",
        (500, 200, 1300, 1000),
        "GROVE",
        ("Gardens for dry summers", "The olive, ten ways"),
        (245, 242, 234),
    ),
    (1024, 0),
)
A.paste(
    cover(
        R + "01.jpg",
        (300, 100, 1200, 1000),
        "Still Life",
        ("A house of oak and stone", "Number 7   Autumn"),
        (40, 46, 48),
        (238, 236, 231),
    ),
    (0, 1024),
)
A.paste(
    cover(
        K,
        (0, int(H * 0.1), int(W * 0.45), int(H * 0.9)),
        "VERANDA",
        ("Light, linen and lime plaster", "The small kitchen issue"),
        (240, 236, 226),
    ),
    (1024, 1024),
)
A.save(T + "mags_photo.png")
g = ImageOps.autocontrast(ImageOps.grayscale(Image.open(R + "02.jpg").crop((0, 30, 480, 670))), cutoff=1)
g = ImageOps.fit(g, (660, 860))
m = Image.new("RGB", (900, 1200), (236, 233, 226))
m.paste(Image.merge("RGB", (g, g.point(lambda v: v * 0.985), g.point(lambda v: v * 0.95))), (120, 150))
m.save(T + "print_photo.png")
