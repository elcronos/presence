"""cut.py story.json out.mp4 [stills dir] : the story of the critic loop as one 4:5 video.
Opening walk, a slider from the finished picture down to its triangles, the critic's words, the same view version by version, the scores, the whole walk.
Everything shown comes from files named in story.json; the words and the scores are the critic's own, copied from its answer.
"""

import json, sys, subprocess, math, os
import numpy as np
from PIL import Image, ImageDraw, ImageFont

C = json.load(open(sys.argv[1]))
OUT = sys.argv[2]
STILLS = sys.argv[3] if len(sys.argv) > 3 else None
W, H, BAR, FPS = 1440, 1800, 190, 24
PH = H - BAR
FD = C.get("fonts", "/usr/share/fonts/opentype/inter/")
font = lambda n, s: ImageFont.truetype(FD + f"Inter-{n}.otf", s)
INK = (11, 16, 15)
ease = lambda u: (lambda u: u * u * (3 - 2 * u))(min(1, max(0, u)))


def crop(im, cx=0.61, cy=0.5, z=1.0):
    """the part of a 16:9 picture that fills the upper frame"""
    w, h = im.size
    ch = h / z
    cw = ch * W / PH
    x = min(max(cx * w - cw / 2, 0), w - cw)
    y = min(max(cy * h - ch / 2, 0), h - ch)
    return im.resize((W, PH), Image.LANCZOS, box=(x, y, x + cw, y + ch))


def bar():
    b = Image.new("RGB", (W, BAR), INK)
    d = ImageDraw.Draw(b)
    d.text((W / 2, 72), C["caption"][0], font=font("SemiBold", 58), fill=(255, 255, 255), anchor="mm")
    d.text((W / 2, 136), C["caption"][1], font=font("Regular", 37), fill=(170, 176, 176), anchor="mm")
    return b


BAR_ = bar()


def pill(im, xy, text, anchor="l", size=40, fill=(18, 22, 22, 215)):
    f = font("SemiBold", size)
    d = ImageDraw.Draw(im, "RGBA")
    w = d.textlength(text, font=f)
    p = size * 0.55
    x = xy[0] if anchor == "l" else xy[0] - w - 2 * p if anchor == "r" else xy[0] - w / 2 - p
    d.rounded_rectangle((x, xy[1], x + w + 2 * p, xy[1] + size * 1.75), size * 0.34, fill=fill)
    d.text((x + p, xy[1] + size * 0.875), text, font=f, fill=(255, 255, 255), anchor="lm")
    return x, x + w + 2 * p


def wrap(d, t, f, w):
    L = []
    q = ""
    for k in t.split():
        if d.textlength((q + " " + k).strip(), font=f) > w:
            L.append(q)
            q = k
        else:
            q = (q + " " + k).strip()
    return L + [q]


def shade(im, y1, a=0.8):
    """darken towards the top so that words can be read; what changes stands lower"""
    g = np.clip((y1 - np.arange(PH)) / y1 * 1.7, 0, 1) ** 0.8 * a
    v = np.asarray(im).astype(np.float32)
    v *= (1 - g)[:, None, None]
    return Image.fromarray(v.astype(np.uint8))


def quote(im, text, u, y=None, size=54, who=None):
    f = font("Medium", size)
    d = ImageDraw.Draw(im, "RGBA")
    L = wrap(d, "“" + text + "”", f, W - 150)
    y = y if y is not None else PH - 70 - len(L) * size * 1.28
    a = int(255 * ease(u))
    if who:
        d.text(
            (75, y - size * 1.0),
            who,
            font=font("SemiBold", int(size * 0.62)),
            fill=(255, 196, 120, a),
            anchor="lm",
        )
    for i, l in enumerate(L):
        d.text((75, y + i * size * 1.28), l, font=f, fill=(255, 255, 255, a), anchor="lt")


def compose(p):
    f = Image.new("RGB", (W, H), INK)
    f.paste(p, (0, 0))
    f.paste(BAR_, (0, PH))
    return f


ff = None
cnt = 0
marks = []


def put(p, name=None):
    global cnt
    f = compose(p)
    ff.stdin.write(np.asarray(f).tobytes())
    cnt += 1
    if name and STILLS:
        f.save(f"{STILLS}/{name}.jpg", quality=90)


def clip(path, t0, t1, center):
    """frames of a film; the crop follows the given centre (seconds, x) with soft corners"""
    w, h = 2560, 1440
    p = subprocess.Popen(
        [
            "ffmpeg",
            "-v",
            "error",
            "-ss",
            str(t0),
            "-i",
            path,
            "-frames:v",
            str(round((t1 - t0) * FPS)),
            "-vf",
            f"scale={w}:{h}",
            "-f",
            "rawvideo",
            "-pix_fmt",
            "rgb24",
            "-",
        ],
        stdout=subprocess.PIPE,
    )
    i = 0
    T = [c[0] for c in center]
    X = [c[1] for c in center]
    while True:
        b = p.stdout.read(w * h * 3)
        if len(b) < w * h * 3:
            break
        t = t0 + i / FPS
        j = max(0, min(len(T) - 2, sum(q <= t for q in T) - 1)) if len(T) > 1 else 0
        cx = X[0] if len(T) == 1 else X[j] + (X[j + 1] - X[j]) * ease((t - T[j]) / (T[j + 1] - T[j]))
        yield i, crop(Image.frombuffer("RGB", (w, h), b), cx)
        i += 1


def slider(S):
    """dividers part the picture into finished, materials, solid and triangles, then triangles take it all"""
    P = [crop(Image.open(p).convert("RGB"), C["cx"]) for p in S["pictures"]]
    N = S["labels"]
    n = len(P)
    T = S["seconds"]
    F = round(T * FPS)
    hold = 0.12
    for i in range(F):
        t = i / F
        xs = []
        for k in range(1, n):
            stop = 1 - (n - k) / n if False else k / n
            a = 0.04 + 0.13 * (k - 1)
            x = 1 + (stop - 1) * ease((t - a) / 0.13)
            b = 0.60 + 0.05 * (k - 1)
            x = x + (0 - x) * ease((t - b) / 0.16)
            xs.append(x)
        xs = [min(xs[k:]) for k in range(len(xs))]
        im = P[0].copy()
        e = [round(x * W) for x in xs] + [W]
        for k in range(1, n):
            if e[k] > e[k - 1]:
                im.paste(P[k].crop((e[k - 1], 0, e[k], PH)), (e[k - 1], 0))
        d = ImageDraw.Draw(im, "RGBA")
        for k in range(n - 1):
            x = e[k]
            if 2 < x < W - 2:
                d.line((x, 0, x, PH), fill=(255, 255, 255, 255), width=5)
                r = 34
                y = PH * 0.56
                d.ellipse((x - r, y - r, x + r, y + r), fill=(255, 255, 255, 255))
                [
                    d.line(
                        [(x + s * 9, y - 11), (x + s * 20, y), (x + s * 9, y + 11)],
                        fill=(25, 30, 30, 255),
                        width=5,
                        joint="curve",
                    )
                    for s in (-1, 1)
                ]
        L = [0] + e[:-1]
        for k in range(n):
            w = e[k] - L[k]
            tw = ImageDraw.Draw(im).textlength(N[k], font=font("SemiBold", 38)) + 42
            if w > tw + 36:
                pill(im, (L[k] + 18, 28), N[k], size=38)
        put(im, {round(F * 0.55): "slider-bands", F - 1: "slider-triangles"}.get(i))
    full, first = P[-1], P[0]  # and back again in one sweep
    for i in range(round(1.2 * FPS)):
        x = round(W * ease(i / (1.0 * FPS)))
        im = full.copy()
        im.paste(first.crop((0, 0, x, PH)), (0, 0))
        d = ImageDraw.Draw(im)
        d.line((x, 0, x, PH), fill=(255, 255, 255), width=5) if 2 < x < W - 2 else None
        put(im)


def words(S):
    base = crop(Image.open(S["picture"]).convert("RGB"), C["cx"])
    F = round(S["seconds"] * FPS)
    n = len(S["quotes"])
    for i in range(F):
        t = i / FPS
        im = Image.eval(base, lambda v: int(v * (1 - 0.42 * ease(t / 0.6))))
        pill(im, (36, 36), S["label"], size=42)
        d = ImageDraw.Draw(im, "RGBA")
        y = PH * 0.24
        d.text(
            (75, y),
            S["head"],
            font=font("Bold", 70),
            fill=(255, 255, 255, int(255 * ease(t / 0.6))),
            anchor="ls",
        )
        d.text(
            (75, y + 52),
            S["sub"],
            font=font("Regular", 36),
            fill=(225, 228, 228, int(255 * ease(t / 0.6))),
            anchor="ls",
        )
        y += 130
        for k, q in enumerate(S["quotes"]):
            f = font("Medium", 50)
            L = wrap(d, "“" + q + "”", f, W - 230)
            u = ease((t - 0.8 - k * (S["seconds"] - 2.2) / n) / 0.45)
            if u > 0:
                d.rounded_rectangle(
                    (60, y, W - 60, y + len(L) * 64 + 54), 22, fill=(10, 14, 14, int(205 * u))
                )
                d.rectangle((60, y + 20, 68, y + len(L) * 64 + 34), fill=(255, 176, 92, int(255 * u)))
                [
                    d.text((105, y + 27 + j * 64), l, font=f, fill=(255, 255, 255, int(255 * u)), anchor="lt")
                    for j, l in enumerate(L)
                ]
            y += len(L) * 64 + 54 + 26
        put(im, "critic" if i == F - 1 else None)


def evolve(S):
    prev = None
    for v in S["versions"]:
        cur = crop(Image.open(v["picture"]).convert("RGB"), C["cx"])
        F = round(v.get("seconds", S["seconds"]) * FPS)
        dark = shade(cur, PH * 0.34, 0.72)
        for i in range(F):
            x = round(W * ease(i / (0.55 * FPS))) if prev else W
            im = dark.copy()
            if x < W:
                q = prev.copy()
                q.paste(dark.crop((0, 0, x, PH)), (0, 0))
                im = q
                ImageDraw.Draw(im).line((x, 0, x, PH), fill=(255, 255, 255), width=5)
            pill(im, (36, 36), v["label"], size=46)
            pill(
                im,
                (W - 36, 36),
                f"{v['score']:.1f} / 10",
                "r",
                46,
                (255, 150, 60, 235) if v.get("best") else (18, 22, 22, 215),
            )
            quote(im, v["quote"], (i / FPS - 0.35) / 0.4, y=215, who=S["who"])
            put(im, f"evolve-{v['label'].lower().replace(' ','-')}" if i == F - 1 else None)
        prev = dark


def scores(S):
    F = round(S["seconds"] * FPS)
    V = S["points"]
    n = len(V)
    x0, x1, y0, y1 = 150, W - 110, PH - 300, 430
    X = lambda i: x0 + (x1 - x0) * i / (n - 1)
    Y = lambda s: y0 + (y1 - y0) * (s - S["low"]) / (10 - S["low"])
    for i in range(F):
        t = i / FPS
        im = Image.new("RGB", (W, PH), (14, 19, 19))
        d = ImageDraw.Draw(im, "RGBA")
        d.text((75, 130), S["title"], font=font("Bold", 68), fill=(255, 255, 255), anchor="ls")
        [
            d.text((75, 190 + j * 46), l, font=font("Regular", 36), fill=(170, 178, 178), anchor="ls")
            for j, l in enumerate(S["sub"])
        ]
        for s in range(math.ceil(S["low"]), 11, S.get("step", 1)):
            d.line((x0 - 30, Y(s), x1 + 30, Y(s)), fill=(255, 255, 255, 26), width=2)
            d.text((x0 - 50, Y(s)), str(s), font=font("Regular", 32), fill=(140, 150, 150), anchor="rm")
        u = ease((t - 0.3) / 0.6)
        d.line(
            (x0 - 30, Y(S["real"]), x0 - 30 + (x1 - x0 + 60) * u, Y(S["real"])),
            fill=(120, 220, 170, 255),
            width=6,
        )
        d.text(
            (x1 + 30, Y(S["real"]) - 34),
            f"Real photos {S['real']:.1f}",
            font=font("SemiBold", 42),
            fill=(120, 220, 170, int(255 * u)),
            anchor="rs",
        )
        g = (t - 0.9) / (S["seconds"] - 3.2) * (n - 1)
        pts = [(X(k), Y(V[k][1])) for k in range(n) if k <= g]
        if 0 < g < n - 1:
            k = int(g)
            f = g - k
            pts.append((X(k) + (X(k + 1) - X(k)) * f, Y(V[k][1]) + (Y(V[k + 1][1]) - Y(V[k][1])) * f))
        if len(pts) > 1:
            d.line(pts, fill=(255, 150, 60), width=9, joint="curve")
        for k in range(n):
            if k <= g:
                x, y = X(k), Y(V[k][1])
                d.ellipse((x - 15, y - 15, x + 15, y + 15), fill=(255, 150, 60))
                d.text(
                    (x, y - 34),
                    f"{V[k][1]:.1f}",
                    font=font("SemiBold", 42),
                    fill=(255, 255, 255),
                    anchor="ms",
                )
            d.text((X(k), y0 + 60), V[k][0], font=font("Regular", 32), fill=(170, 178, 178), anchor="mm")
        d.text(
            (75, PH - 110),
            S["foot"],
            font=font("Medium", 44),
            fill=(255, 255, 255, int(255 * ease((t - S["seconds"] + 2.6) / 0.5))),
            anchor="ls",
        )
        put(im, "scores" if i == F - 1 else None)


def film(S):
    for i, p in clip(S["film"], S["from"], S["to"], S["center"]):
        if S.get("label") and i < 3.5 * FPS:
            pill(p, (36, 36), S["label"], size=42)
        put(p, S.get("still") if i == round(S.get("at", 1) * FPS) else None)


total = 0
tmp = OUT + ".v.mp4"
if STILLS:
    os.makedirs(STILLS, exist_ok=True)
ff = subprocess.Popen(
    [
        "ffmpeg",
        "-v",
        "error",
        "-y",
        "-f",
        "rawvideo",
        "-pix_fmt",
        "rgb24",
        "-s",
        f"{W}x{H}",
        "-r",
        str(FPS),
        "-i",
        "-",
        "-vf",
        "scale=out_color_matrix=bt709:out_range=tv",
        "-c:v",
        "libx264",
        "-preset",
        "medium",
        "-crf",
        "17",
        "-pix_fmt",
        "yuv420p",
        "-color_primaries",
        "bt709",
        "-color_trc",
        "bt709",
        "-colorspace",
        "bt709",
        "-movflags",
        "+faststart",
        tmp,
    ],
    stdin=subprocess.PIPE,
)
for S in C["parts"]:
    a = cnt
    globals()[S["kind"]](S)
    marks.append((S["kind"], a / FPS, cnt / FPS, S))
    print(S["kind"], round(a / FPS, 2), round(cnt / FPS, 2), flush=True)
ff.stdin.close()
ff.wait()
# sound: the walk brings its own; everything between the first film and the last has one calm bed that never repeats (music.py)
from itertools import groupby

cmd = ["ffmpeg", "-v", "error", "-y", "-i", tmp]
fl = []
k = 1
bed = OUT + ".bed.wav"
for walk, g in groupby(marks, lambda m: m[0] == "film"):
    g = list(g)
    for a, b, S in ([m[1:] for m in g] if walk else [(g[0][1], g[-1][2], None)]):
        if walk:
            cmd += ["-ss", str(S["from"]), "-t", str(b - a), "-i", S["film"]]
            f0, f1, lead = 0.5, 0.5, 0
        else:
            subprocess.check_call(
                [
                    sys.executable,
                    os.path.join(os.path.dirname(os.path.abspath(__file__)), "music.py"),
                    bed,
                    f"{b-a+.6:.3f}",
                ]
            )
            cmd += ["-i", bed]
            f0, f1, lead = 0.05, 0.05, 0.3
        L = b - a + 2 * lead
        at = int(max(0, a - lead) * 1000)
        fl.append(
            f"[{k}:a]aresample=48000,atrim=0:{L:.3f},afade=t=in:d={f0},afade=t=out:st={max(0,L-f1):.3f}:d={f1},adelay={at}|{at}[s{k}]"
        )
        k += 1
fl.append("".join(f"[s{i}]" for i in range(1, k)) + f"amix=inputs={k-1}:normalize=0:duration=longest[a]")
subprocess.check_call(
    cmd
    + [
        "-filter_complex",
        ";".join(fl),
        "-map",
        "0:v",
        "-map",
        "[a]",
        "-c:v",
        "copy",
        "-c:a",
        "aac",
        "-b:a",
        "192k",
        "-t",
        f"{cnt/FPS:.3f}",
        "-movflags",
        "+faststart",
        OUT,
    ]
)
os.remove(tmp)
os.path.exists(bed) and os.remove(bed)
print("CUT", cnt, "frames", round(cnt / FPS, 1), "s")
