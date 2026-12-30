"""Tailored folds on the simulated sheets: each fold is one authored curve on the cloth with its own width, height and
asymmetric shoulder, so it reads as a crease under load rather than noise. Heights are metres along the posed normal.
Cloth never goes closer to the body than `gap`, measured in the pose the state was simulated in."""

from cloth import *

ss = lambda a, b, x: (lambda t: t * t * (3 - 2 * t))(np.clip((x - a) / (b - a), 0, 1))
pn = native.perlin


def curve(q, pl, n=40):
    from scipy.interpolate import CubicSpline

    pl = np.asarray(pl, float)
    t = np.r_[0, np.cumsum(np.linalg.norm(np.diff(pl, axis=0), axis=1))]
    c = (CubicSpline(t, pl) if len(pl) > 2 else lambda x: pl[0] + (pl[1] - pl[0]) * (x / t[-1])[:, None])(
        np.linspace(0, t[-1], n)
    )
    best = np.full(len(q), 9.0)
    s = np.zeros(len(q))
    sd = np.zeros(len(q))
    for i in range(n - 1):
        a, e = c[i], c[i + 1] - c[i]
        u = np.clip(((q - a) @ e) / (e @ e), 0, 1)
        d = q - a - u[:, None] * e
        r = np.hypot(d[:, 0], d[:, 1])
        m = r < best
        best[m] = r[m]
        s[m] = ((i + u) / (n - 1))[m]
        sd[m] = np.sign(e[0] * d[:, 1] - e[1] * d[:, 0])[m]
    return best * sd, s


def ridge(q, pl, amp, w, rise=0.18, fall=0.35, lean=0.35, seed=0):
    """amp, w in mm. steeper on one side, shallow valley beside it, fades in and out along the curve"""
    d, s = curve(q, pl)
    d = d * 1000
    ww = w * (1 + lean * np.sign(d))
    wob = 1 + 0.3 * pn(np.stack([s * 3, np.full_like(s, seed * 3.1), 0 * s], 1), 1.0, seed + 3)
    e = ss(0, rise, s) * (1 - ss(1 - fall, 1, s)) * wob
    return (
        amp
        * 1e-3
        * e
        * (
            np.exp(-((d / ww) ** 2))
            - 0.38 * np.exp(-(((d - 1.9 * w) / (1.1 * w)) ** 2))
            - 0.25 * np.exp(-(((d + 2.1 * w) / (1.2 * w)) ** 2))
        )
    )


def crumple(r, seed, lam, stretch=(1, 1, 1)):
    """broad soft planes that meet in rounded creases, as washed cotton dries"""
    q = np.asarray(r) * np.array(stretch) / lam
    a = pn(q, 1.0, seed)
    b = pn(q, 1.9, seed + 7)
    return np.sqrt(a * a + 0.006) * -1.6 + 0.45 + 0.35 * (np.sqrt(b * b + 0.01) * -1.4 + 0.35)


def apply(x, T, h, Bp, Bt, gap=0.0025, maxin=0.006):
    """raise h along the normal; inward parts are limited to the free space above the body"""
    n = vnormals(x, T)
    g = Grid(Bp, Bt, 0.02)
    t, q, b = g.closest(x, 0.12)
    far = t < 0
    T_ = Bt[t]
    bn_ = vnormals(Bp, Bt)
    nb = (bn_[T_] * b[..., None]).sum(1)
    free = ((x - q) * nb).sum(1)
    free[far] = 0.12
    room = np.clip(free - gap, 0, maxin)
    h = np.maximum(h, -room)
    return x + n * h[:, None]


def legcoord(r, axis):
    """(arc length around the leg from its front, + lateral, height) of the undraped leg"""
    y = r[:, 1]
    sg = np.sign(r[:, 0])
    cx = np.interp(y, axis["y"], axis["cx"])
    cz = np.interp(y, axis["y"], axis["cz"])
    return np.arctan2(np.abs(r[:, 0]) - cx, -(r[:, 2] - cz)), sg


def legaxis(r):
    ys = np.linspace(0.03, 1.02, 34)
    cx = []
    cz = []
    for y in ys:
        v = r[(np.abs(r[:, 1] - y) < 0.02) & (r[:, 0] > 0.004)]
        cx.append((v[:, 0].min() + v[:, 0].max()) / 2)
        cz.append((v[:, 2].min() + v[:, 2].max()) / 2)
    return dict(y=ys, cx=np.array(cx), cz=np.array(cz))


# (angle deg from the front, + lateral; rest height m), height mm, half width mm
SEAT = [  # hip crease: rays from the crotch across the lap
    ([(-74, 0.800), (-35, 0.812), (5, 0.836), (48, 0.868)], 7.5, 11),
    ([(-70, 0.778), (-30, 0.778), (15, 0.790), (62, 0.812)], 7.0, 10),
    ([(-72, 0.752), (-38, 0.742), (0, 0.738), (45, 0.748)], 6.5, 11),
    ([(-76, 0.728), (-48, 0.704), (-18, 0.684), (8, 0.668)], 6.0, 12),
    ([(-80, 0.690), (-58, 0.650), (-34, 0.618)], 4.2, 12),
    ([(80, 0.820), (55, 0.790), (30, 0.772)], 4.5, 10),
    ([(95, 0.790), (62, 0.752), (34, 0.728)], 3.8, 12),
    # long drag lines down the thigh toward the knee
    ([(-46, 0.70), (-34, 0.64), (-26, 0.565)], 4.0, 13),
    ([(40, 0.735), (48, 0.66), (46, 0.58)], 4.4, 14),
    ([(5, 0.715), (14, 0.655), (10, 0.59)], 3.0, 13),
    ([(-88, 0.70), (-84, 0.62), (-98, 0.53)], 3.6, 13),
    ([(84, 0.71), (88, 0.62), (100, 0.53)], 3.6, 14),
    # knee: gathers into the hollow behind, starting beside the kneecap
    ([(42, 0.548), (80, 0.526), (125, 0.508), (178, 0.503)], 6.0, 9),
    ([(34, 0.505), (74, 0.492), (120, 0.482), (176, 0.478)], 7.0, 9),
    ([(38, 0.462), (80, 0.456), (130, 0.452), (178, 0.450)], 6.0, 10),
    ([(48, 0.425), (92, 0.418), (150, 0.420)], 4.5, 11),
    ([(-44, 0.545), (-82, 0.522), (-128, 0.506), (-178, 0.500)], 6.0, 9),
    ([(-36, 0.500), (-78, 0.488), (-124, 0.480), (-176, 0.476)], 6.6, 9),
    ([(-40, 0.458), (-84, 0.450), (-134, 0.448), (-178, 0.446)], 5.6, 10),
    # shin: diagonal hang from the knee
    ([(-22, 0.455), (-30, 0.38), (-62, 0.28), (-95, 0.19)], 4.0, 13),
    ([(26, 0.450), (36, 0.36), (66, 0.25), (104, 0.17)], 4.4, 13),
    ([(4, 0.42), (8, 0.33), (20, 0.23)], 2.6, 13),
    # inner thigh and the slack just above the knee, both in view from the eyes
    ([(-100, 0.755), (-94, 0.69), (-88, 0.63), (-70, 0.575)], 5.0, 11),
    ([(-118, 0.70), (-108, 0.63), (-92, 0.565)], 4.0, 12),
    ([(-60, 0.602), (-28, 0.588), (10, 0.596)], 2.6, 12),
    ([(66, 0.60), (38, 0.575), (14, 0.560)], 3.0, 12),
    # break over the instep
    ([(-82, 0.090), (-40, 0.074), (0, 0.080), (44, 0.070), (86, 0.088)], 5.0, 9),
    ([(-70, 0.122), (-25, 0.110), (20, 0.118), (70, 0.108)], 4.2, 10),
    ([(30, 0.165), (66, 0.146), (110, 0.150)], 3.6, 11),
]
STAND = [  # whiskers and the lift off the hip
    ([(-74, 0.800), (-30, 0.812), (12, 0.830), (50, 0.852)], 4.6, 11),
    ([(-74, 0.776), (-34, 0.776), (4, 0.784), (36, 0.798)], 4.2, 10),
    ([(-76, 0.748), (-44, 0.734), (-12, 0.728)], 3.2, 11),
    # drag under the seat
    ([(-98, 0.790), (-135, 0.758), (-172, 0.742)], 3.2, 13),
    ([(-104, 0.748), (-140, 0.704), (-168, 0.672)], 2.8, 14),
    ([(104, 0.770), (140, 0.742), (172, 0.700)], 2.4, 14),
    # slack behind and beside the knee
    ([(74, 0.560), (116, 0.532), (158, 0.500)], 3.0, 12),
    ([(-70, 0.520), (-112, 0.498), (-158, 0.462)], 3.4, 12),
    ([(92, 0.470), (134, 0.446), (172, 0.408)], 2.8, 13),
    ([(-52, 0.545), (-86, 0.512), (-114, 0.470)], 2.4, 13),
    ([(28, 0.480), (58, 0.448), (92, 0.424)], 2.6, 13),
    ([(-20, 0.60), (-12, 0.50), (-30, 0.38)], 2.4, 15),
    ([(46, 0.66), (54, 0.54), (48, 0.40)], 2.6, 15),
    # break: cloth stacks on the foot, front heavier than back
    ([(-92, 0.106), (-44, 0.074), (0, 0.068), (48, 0.076), (98, 0.104)], 8.0, 9.5),
    ([(-84, 0.146), (-36, 0.114), (10, 0.106), (56, 0.118), (104, 0.150)], 7.0, 10),
    ([(-60, 0.186), (-14, 0.158), (36, 0.154), (82, 0.180)], 5.0, 11),
    ([(20, 0.224), (58, 0.200), (100, 0.206)], 3.4, 12),
    ([(140, 0.098), (178, 0.086), (-140, 0.100)], 3.8, 10),
]


def trousers(x, r, T, state, Bp, Bt):
    ax = legaxis(r)
    th, sg = legcoord(r, ax)
    y = r[:, 1]
    h = np.zeros(len(r))
    rng = np.random.default_rng(21 if state == "seat" else 22)
    R = 0.088
    for side in (-1, 1):
        m = np.where(sg == side)[0]
        for k, (pl, a, w) in enumerate(SEAT if state == "seat" else STAND):
            pl = np.array(pl, float)
            pl = pl + rng.normal(0, 1, pl.shape) * [4.5, 0.0045] + [rng.normal(0, 5), rng.normal(0, 0.006)]
            ang = np.unwrap(np.radians(pl[:, 0]))
            c0 = ang.mean()
            a_ = a * rng.uniform(0.72, 1.25) * (1.7 if state == "seat" and pl[:, 1].mean() > 0.54 else 1.0)
            w_ = w * rng.uniform(0.9, 1.2)
            t = (th[m] - c0 + np.pi) % (2 * np.pi) - np.pi
            h[m] += ridge(
                np.stack([t * R, y[m]], 1),
                np.stack([(ang - c0) * R, pl[:, 1]], 1),
                a_,
                w_,
                lean=rng.choice([-0.35, 0.35]),
                seed=k + 40 * (side > 0),
            )
    c = (2.8e-3 if state == "seat" else 1.5e-3) * crumple(r, 5, 0.060, (1, 0.75, 1)) + (
        1.1e-3 if state == "seat" else 0.5e-3
    ) * crumple(r, 9, 0.031)
    h = h + c * (1 - ss(0.93, 0.99, y))
    h = (
        h * (1 - ss(0.955, 1.0, y)) * ss(0.022, 0.060, y) * (1 - 0.7 * np.exp(-((r[:, 0] / 0.012) ** 2)))
    )  # band, hem and rise seam hold flat
    if state == "seat":
        back = ss(1.7, 2.3, np.abs(th)) * ss(0.55, 0.62, y)
        h = h * (1 - 0.85 * back)  # sat-on cloth is pressed flat
    if state == "seat":  # the resting hand flattens the cloth under it
        a = np.degrees(th)
        z = ss(-86, -68, a) * (1 - ss(20, 36, a)) * ss(0.565, 0.595, y) * (1 - ss(0.690, 0.715, y))
        h = h * (1 - 0.75 * z) - 0.0035 * z
    return apply(x, T, h, Bp, Bt)


def lap_drop(x, r, T, tx, tT, S):
    """The seated front tail is one light layer: let it sink until it lies on the thighs and sag between them."""
    g = Grid(tx, tT, 0.015)
    tn = vnormals(tx, tT)
    w = (1 - ss(0.905, 1.0, r[:, 1])) * (1 - ss(-0.01, 0.05, r[:, 2]))
    x0 = x.copy()
    for it in range(48):
        t, q, b = g.closest(x, 0.06)
        n = (tn[tT[t]] * b[..., None]).sum(1)
        d = ((x - q) * n).sum(1)
        d[t < 0] = 0.03
        up = np.where(t >= 0, ss(0.15, 0.6, n[:, 1]), 1) * (1 - ss(0.13, 0.17, np.abs(r[:, 0])))
        left = 1 - ss(0.014, 0.036, x0[:, 1] - x[:, 1])  # stiffness: the tail bridges, it does not pour
        st = np.clip(d - 0.0045, 0, 0.003) * w * up * left
        mv = np.zeros_like(x)
        mv[:, 1] = -st
        for _ in range(14):
            mv = 0.4 * mv + 0.6 * (S @ mv)
        x = x + mv
    print("lap drop max mm", np.linalg.norm(x - x0, axis=1).max() * 1000)
    return x


def despike(x, r, T, S, lim=0.0045, it=40, low=0.72):
    """flatten only the places where the solver folded the sheet onto itself"""
    n0 = x - S @ x
    k = np.linalg.norm(n0, axis=1)
    fn = vnormals(x, T)
    tn = np.cross(x[T[:, 1]] - x[T[:, 0]], x[T[:, 2]] - x[T[:, 0]])
    tn /= np.maximum(np.linalg.norm(tn, axis=1, keepdims=True), 1e-12)
    bad = np.zeros(len(x))
    d = (tn[:, None] * fn[T]).sum(2).min(1)
    bad[T[d < low].ravel()] = 1
    bad[k > lim] = 1
    bd = np.zeros(len(x), bool)
    [bd.__setitem__(l, True) for l in loops(T)]
    m = bad.copy()
    for _ in range(4):
        m = np.maximum(m, 0.95 * (S @ m > 0.12) * np.maximum(m, S @ m * 2).clip(0, 1))
    m = (S @ (S @ m)) * (~bd)
    print("despike", int(bad.sum()), "->", int((m > 0.05).sum()))
    m = np.clip(m, 0, 0.85)[:, None]
    for _ in range(it):
        x = x * (1 - m) + m * (S @ x)
    return x


def shirt(x, r, T, state, Bp, Bt, hd):
    X, y, z = r.T
    ang = np.arctan2(X / 0.19, -z / 0.13)
    arm = ss(-0.02, 0.05, np.abs(X) - (0.190 + np.maximum(0, 1.30 - y) * 0.9) * np.where(y > 1.02, 1, 9))
    h = np.zeros(len(r))
    rng = np.random.default_rng(31)
    R = 0.165
    dg = np.degrees
    tq = np.stack([ang * R, y], 1)
    B = [
        ([(62, 1.02), (82, 1.045), (108, 1.032)], 4.6, 11),
        ([(58, 1.075), (84, 1.092), (118, 1.070)], 4.2, 12),
        ([(66, 1.125), (92, 1.150), (120, 1.138)], 3.2, 12),
        ([(38, 1.29), (30, 1.20), (24, 1.09)], 2.8, 15),
        ([(60, 1.30), (50, 1.19), (52, 1.10)], 3.0, 15),
        ([(18, 1.02), (26, 0.955), (24, 0.880)], 3.4, 15),
        ([(50, 1.0), (58, 0.93), (54, 0.862)], 4.2, 16),
        ([(98, 1.0), (92, 0.93), (96, 0.87)], 3.8, 15),
        ([(128, 1.06), (152, 1.075), (172, 1.055)], 4.6, 13),
        ([(120, 1.11), (146, 1.130), (168, 1.120)], 3.6, 13),
        ([(140, 1.33), (146, 1.22), (138, 1.10)], 3.2, 17),
        ([(150, 0.99), (144, 0.92), (152, 0.84)], 3.8, 16),
    ]
    if state == "seat":
        B = (
            B[:7]
            + [
                ([(24, 0.985), (48, 0.972), (80, 0.990)], 4.8, 10),
                ([(16, 0.945), (40, 0.930), (70, 0.944)], 3.6, 11),
                ([(30, 1.03), (58, 1.015), (92, 1.04)], 5.0, 11),
                ([(6, 0.968), (26, 0.955), (52, 0.962)], 6.5, 9),
                ([(10, 0.925), (34, 0.905), (62, 0.918)], 6.0, 10),
                ([(8, 1.010), (30, 1.000), (60, 1.012)], 6.5, 9),
                ([(14, 0.900), (20, 0.865), (16, 0.835)], 6.0, 11),
                ([(44, 0.905), (40, 0.870), (46, 0.835)], 6.5, 12),
            ]
            + B[8:10]
            + [([(118, 1.0), (142, 0.985), (168, 0.995)], 5.2, 12)]
        )
    for side in (-1, 1):
        for k, (pl, a, w) in enumerate(B):
            pl = np.array(pl, float)
            pl = pl + rng.normal(0, 1, pl.shape) * [3.5, 0.006] + [rng.normal(0, 5), rng.normal(0, 0.010)]
            h += ridge(
                tq * [side, 1],
                np.stack([np.radians(pl[:, 0]) * R, pl[:, 1]], 1),
                a * rng.uniform(0.7, 1.3),
                w * rng.uniform(0.9, 1.2),
                lean=rng.choice([-0.3, 0.3]),
                seed=k + 50 * (side > 0),
            ) * (1 - arm)
    # hem: long uneven waves which grow toward the free edge
    k = 1 - ss(0.84, 0.99, y)
    wv = pn(np.stack([X, y * 0.25, z], 1), 11.0, 61, 2)
    h += (0.0065 if state != "seat" else 0.0070) * k * (wv + 0.25) * (1 - arm)
    # sleeves: folds fan out from the inside of the elbow, softer rings above it
    for s in "lr":
        sg = -1 if s == "l" else 1
        a, e, w = hd["upperarm_" + s], hd["lowerarm_" + s], hd["hand_" + s]
        ua = (e - a) / np.linalg.norm(e - a)
        f = (w - e) / np.linalg.norm(w - e)
        m = np.where((X * sg > 0.17) & (y > 1.0) & (arm > 0.02))[0]
        p = r[m] - e
        bis = f - ua
        bis /= np.linalg.norm(bis)
        sd = np.cross(ua, f)
        sd /= np.linalg.norm(sd)
        al = p @ ((ua + f) / np.linalg.norm(ua + f))
        ph = np.arctan2(p @ sd, p @ bis + 0.028)
        Q = np.stack([ph * 0.062, al], 1)
        K = 1.0 if state != "elb" else 1.5
        hh = np.zeros(len(m))
        for j, (pl, am, wd) in enumerate(
            [
                ([(-125, 0.022), (-50, 0.004), (0, -0.001), (55, 0.006), (130, 0.026)], 5.2, 9),
                ([(-120, -0.030), (-45, -0.022), (10, -0.020), (70, -0.026), (126, -0.036)], 5.0, 9),
                ([(-100, 0.056), (-40, 0.030), (5, 0.024), (50, 0.034), (96, 0.060)], 3.6, 9),
                ([(-96, -0.075), (-40, -0.056), (14, -0.052), (80, -0.064)], 4.2, 11),
                ([(-70, -0.115), (-10, -0.098), (60, -0.104)], 3.6, 12),
                ([(120, -0.09), (165, -0.12), (200, -0.16)], 3.0, 13),
            ]
        ):
            pl = np.array(pl, float)
            pl = pl + rng.normal(0, 1, pl.shape) * [5, 0.004] + [0, rng.normal(0, 0.005)]
            hh += ridge(
                Q,
                np.stack([np.radians(pl[:, 0]) * 0.062, pl[:, 1]], 1),
                am * K * rng.uniform(0.8, 1.25),
                wd,
                lean=0.3 * sg,
                seed=j + 90,
            )
        h[m] += hh * arm[m] * (1 - ss(0.052, 0.075, (r[m] - e) @ f))  # rolled cuff stays put
    q_ = (1 - ss(0.98, 1.10, y)) * (state == "seat")
    h += (1.6e-3 + 1.8e-3 * q_) * crumple(r, 15, 0.066, (1, 0.7, 1)) + (0.5e-3 + 0.9e-3 * q_) * crumple(
        r, 19, 0.032
    )
    front = np.exp(-((X / 0.030) ** 4)) * (z < 0)
    h *= (1 - 0.96 * front) * (1 - ss(1.36, 1.44, y))
    return apply(
        x, T, h + 0.0025 * ss(1.12, 1.2, y) * (1 - ss(1.40, 1.46, y)) * (1 - arm), Bp, Bt, gap=0.0015
    )
